import io
import json
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.annotation import AnnotationCreate, AnnotationResponse
from app.services.dataset_service import get_dataset
from app.services.annotation_service import (
    list_annotations,
    create_annotation,
    delete_annotation,
)
from app.services.upload_service import get_file_path

router = APIRouter()


@router.get("/", response_model=list[AnnotationResponse])
def get_annotations(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    return list_annotations(db, dataset_id, current_user.id)


@router.post("/", response_model=AnnotationResponse, status_code=201)
def add_annotation(
    data: AnnotationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, data.dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    return create_annotation(db, data)


@router.delete("/{annotation_id}")
def remove_annotation(
    annotation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not delete_annotation(db, annotation_id, current_user.id):
        raise HTTPException(status_code=404, detail="Annotation not found.")

    return {"message": "Annotation deleted."}


@router.get("/export/yolo/{dataset_id}")
def export_yolo(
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
            detail="YOLO export is available only for image datasets.",
        )

    annotations = list_annotations(db, dataset_id, current_user.id)

    classes = sorted({item.class_name for item in annotations})
    class_ids = {name: index for index, name in enumerate(classes)}

    image_filename = Path(dataset.original_filename).name
    image_stem = Path(image_filename).stem
    label_filename = f"{image_stem}.txt"

    label_lines = []

    for item in annotations:
        center_x = (item.x_min + item.x_max) / 2
        center_y = (item.y_min + item.y_max) / 2
        width = item.x_max - item.x_min
        height = item.y_max - item.y_min

        label_lines.append(
            f"{class_ids[item.class_name]} "
            f"{center_x:.6f} "
            f"{center_y:.6f} "
            f"{width:.6f} "
            f"{height:.6f}"
        )

    labels_content = "\n".join(label_lines)

    if label_lines:
        labels_content += "\n"

    names_yaml = "\n".join(
        f"  {index}: {json.dumps(name, ensure_ascii=False)}"
        for index, name in enumerate(classes)
    )

    data_yaml = (
        "path: .\n"
        "train: images\n"
        "val: images\n"
        f"nc: {len(classes)}\n"
        "names:\n"
        f"{names_yaml}\n"
    )

    zip_buffer = io.BytesIO()

    try:
        with get_file_path(dataset.stored_filename) as image_path:
            with zipfile.ZipFile(
                zip_buffer,
                mode="w",
                compression=zipfile.ZIP_DEFLATED,
            ) as archive:

                archive.write(
                    image_path,
                    arcname=f"images/{image_filename}",
                )

                archive.writestr(
                    f"labels/{label_filename}",
                    labels_content,
                )

                archive.writestr(
                    "classes.txt",
                    "\n".join(classes) + ("\n" if classes else ""),
                )

                archive.writestr(
                    "data.yaml",
                    data_yaml,
                )

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Stored image file not found.",
        )

    zip_buffer.seek(0)

    return Response(
        content=zip_buffer.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": (
                f'attachment; filename="yolo-export-{dataset_id}.zip"'
            )
        },
    )
