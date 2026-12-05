from sqlalchemy.orm import Session

from app.models.dataset import Dataset
from app.models.project import Project


def list_datasets(db: Session, owner_id: int):
    return (
        db.query(Dataset)
        .join(Project, Dataset.project_id == Project.id)
        .filter(Project.owner_id == owner_id)
        .order_by(Dataset.created_at.desc())
        .all()
    )


def get_dataset(db: Session, dataset_id: int, owner_id: int):
    return (
        db.query(Dataset)
        .join(Project, Dataset.project_id == Project.id)
        .filter(
            Dataset.id == dataset_id,
            Project.owner_id == owner_id
        )
        .first()
    )


def delete_dataset(db: Session, dataset: Dataset):
    db.delete(dataset)
    db.commit()
