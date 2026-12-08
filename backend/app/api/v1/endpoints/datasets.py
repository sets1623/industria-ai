from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.database.session import get_db
from app.core.config import settings
from app.core.security import get_current_user
from app.models.user import User
from app.models.project import Project
from app.models.dataset import Dataset
from app.schemas.dataset import DatasetResponse
from app.services.dataset_service import (
    list_datasets,
    get_dataset,
    delete_dataset,
)
from app.services.dataset_analysis_service import analyze_csv
from app.services.industrial_intelligence_service import validate_industrial_csv
from app.services.upload_service import upload_file, get_file_path, delete_file


class IndustrialIntelligenceConfig(BaseModel):
    engineering_limits: dict[str, dict[str, float | None]] = Field(
        default_factory=dict
    )
    target_columns: list[str] = Field(default_factory=list)
    timestamp_column: str | None = None
    flatline_min_run: int = Field(default=5, ge=3, le=50000)
    spike_z_threshold: float = Field(default=6.0, gt=0, le=100)


router = APIRouter()

ALLOWED_TYPES = {
    ".jpg": "image",
    ".jpeg": "image",
    ".png": "image",
    ".mp4": "video",
    ".avi": "video",
    ".mov": "video",
    ".csv": "sensor_data",
    ".pdf": "document",
}


def _stream_stored_file(
    stored_filename: str,
    content_type: str,
    download_name: str | None = None,
):
    file_context = get_file_path(stored_filename)

    try:
        path = file_context.__enter__()
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Stored file not found.",
        )

    def file_iterator():
        try:
            with path.open("rb") as handle:
                while True:
                    chunk = handle.read(1024 * 1024)
                    if not chunk:
                        break
                    yield chunk
        finally:
            file_context.__exit__(None, None, None)

    headers = {}

    if download_name:
        headers["Content-Disposition"] = (
            f"attachment; filename*=UTF-8''{quote(download_name, safe='')}"
        )

    return StreamingResponse(
        file_iterator(),
        media_type=content_type,
        headers=headers,
    )


@router.get("/", response_model=list[DatasetResponse])
def get_all_datasets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_datasets(db, current_user.id)


@router.post("/", response_model=DatasetResponse, status_code=201)
async def upload_dataset(
    project_id: int = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not name.strip() or len(name) > 120:
        raise HTTPException(
            status_code=400,
            detail="Dataset name must contain 1-120 characters.",
        )

    project = (
        db.query(Project)
        .filter(
            Project.id == project_id,
            Project.owner_id == current_user.id,
        )
        .first()
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Selected project does not exist.",
        )

    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file format.",
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    stored_filename = f"{uuid4().hex}{extension}"
    total_size = 0
    temporary_path = None
    uploaded = False

    try:
        with NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            prefix="industria-upload-",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)

        with temporary_path.open("wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB upload limit.",
                    )

                output.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Empty files cannot be uploaded.",
            )

        content_type = file.content_type or "application/octet-stream"

        upload_file(
            temporary_path,
            stored_filename,
            content_type,
        )
        uploaded = True

        dataset = Dataset(
            project_id=project_id,
            name=name.strip(),
            original_filename=Path(file.filename or "upload").name[:255],
            stored_filename=stored_filename,
            data_type=ALLOWED_TYPES[extension],
            content_type=content_type,
            file_size=total_size,
            description=description.strip(),
        )

        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        return dataset

    except Exception:
        db.rollback()

        if uploaded:
            try:
                delete_file(stored_filename)
            except Exception:
                pass

        raise

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

        await file.close()


@router.get("/{dataset_id}/download")
def download_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    return _stream_stored_file(
        dataset.stored_filename,
        dataset.content_type,
        dataset.original_filename,
    )


@router.delete("/{dataset_id}")
def remove_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    delete_file(dataset.stored_filename)
    delete_dataset(db, dataset)

    return {"message": "Dataset deleted successfully."}


@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    if dataset.data_type != "image":
        raise HTTPException(
            status_code=415,
            detail="Only image datasets can be previewed.",
        )

    return _stream_stored_file(
        dataset.stored_filename,
        dataset.content_type,
    )


@router.get("/{dataset_id}/analysis")
def analyze_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    if dataset.data_type != "sensor_data":
        raise HTTPException(
            status_code=415,
            detail="Analysis is currently available only for CSV datasets.",
        )

    try:
        with get_file_path(dataset.stored_filename) as path:
            return analyze_csv(path)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Stored dataset file not found.",
        )


@router.post("/{dataset_id}/industrial-intelligence")
def run_industrial_intelligence(
    dataset_id: int,
    config: IndustrialIntelligenceConfig,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    if dataset.data_type != "sensor_data":
        raise HTTPException(
            status_code=415,
            detail="Industrial intelligence is currently available only for CSV datasets.",
        )

    try:
        with get_file_path(dataset.stored_filename) as path:
            return validate_industrial_csv(
                path,
                config.model_dump(exclude_none=True),
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Stored dataset file not found.",
        )
