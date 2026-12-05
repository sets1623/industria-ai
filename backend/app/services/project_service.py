from sqlalchemy.orm import Session

from app.models.project import Project
from app.schemas.project import ProjectCreate


def create_project(db: Session, data: ProjectCreate, owner_id: int):
    project = Project(
        owner_id=owner_id,
        name=data.name.strip(),
        industry=data.industry.strip(),
        description=data.description.strip()
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    return project


def get_projects(db: Session, owner_id: int):
    return (
        db.query(Project)
        .filter(Project.owner_id == owner_id)
        .order_by(Project.created_at.desc())
        .all()
    )


def delete_project(db: Session, project_id: int, owner_id: int):
    project = (
        db.query(Project)
        .filter(
            Project.id == project_id,
            Project.owner_id == owner_id
        )
        .first()
    )

    if project is None:
        return False

    db.delete(project)
    db.commit()

    return True
