from sqlalchemy.orm import Session

from app.models.annotation import Annotation
from app.models.dataset import Dataset
from app.models.project import Project
from app.schemas.annotation import AnnotationCreate


def list_annotations(db: Session, dataset_id: int, owner_id: int):
    return (
        db.query(Annotation)
        .join(Dataset, Annotation.dataset_id == Dataset.id)
        .join(Project, Dataset.project_id == Project.id)
        .filter(
            Annotation.dataset_id == dataset_id,
            Project.owner_id == owner_id,
        )
        .order_by(Annotation.id.asc())
        .all()
    )


def create_annotation(db: Session, data: AnnotationCreate):
    annotation = Annotation(**data.model_dump())
    db.add(annotation)
    db.commit()
    db.refresh(annotation)
    return annotation


def delete_annotation(db: Session, annotation_id: int, owner_id: int):
    annotation = (
        db.query(Annotation)
        .join(Dataset, Annotation.dataset_id == Dataset.id)
        .join(Project, Dataset.project_id == Project.id)
        .filter(
            Annotation.id == annotation_id,
            Project.owner_id == owner_id,
        )
        .first()
    )

    if annotation is None:
        return False

    db.delete(annotation)
    db.commit()
    return True
