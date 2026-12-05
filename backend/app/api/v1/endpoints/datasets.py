from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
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


class IndustrialIntelligenceConfig(BaseModel):
    engineering_limits: dict[str, dict[str, float | None]] = Field(
        default_factory=dict
    )
    target_columns: list[str] = Field(default_factory=list)
    timestamp_column: str | None = None
    flatline_min_run: int = Field(default=5, ge=3, le=50000)
    spike_z_threshold: float = Field(default=6.0, gt=0, le=100)


router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[5] / "storage" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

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
            detail="Dataset name must contain 1–120 characters.",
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
    destination = UPLOAD_DIR / stored_filename
    total_size = 0

    try:
        with destination.open("wb") as output:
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

        dataset = Dataset(
            project_id=project_id,
            name=name.strip(),
            original_filename=Path(file.filename or "upload").name[:255],
            stored_filename=stored_filename,
            data_type=ALLOWED_TYPES[extension],
            content_type=file.content_type or "application/octet-stream",
            file_size=total_size,
            description=description.strip(),
        )

        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        return dataset

    except Exception:
        db.rollback()

        if destination.exists():
            destination.unlink()

        raise

    finally:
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

    path = UPLOAD_DIR / dataset.stored_filename

    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored file not found.")

    return FileResponse(
        path,
        filename=dataset.original_filename,
        media_type=dataset.content_type,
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

    path = UPLOAD_DIR / dataset.stored_filename

    delete_dataset(db, dataset)

    if path.is_file():
        path.unlink()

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

    path = UPLOAD_DIR / dataset.stored_filename

    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored image not found.")

    return FileResponse(path, media_type=dataset.content_type)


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

    path = UPLOAD_DIR / dataset.stored_filename

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Stored dataset file not found.",
        )

    try:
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

    path = UPLOAD_DIR / dataset.stored_filename

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Stored dataset file not found.",
        )

    try:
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
