import sqlite3
from pathlib import Path
from datetime import datetime
from getpass import getpass

from app.database.session import SessionLocal, engine
from app.models.user import User
from app.models.project import Project
from app.models.dataset import Dataset

db = SessionLocal()

try:
    print("\n========== INDUSTRIA AI OWNERSHIP TRANSFER ==========")

    old_user = db.query(User).filter(
        User.id == 1,
        User.email == "setstamil@gmai.com"
    ).first()

    new_user = db.query(User).filter(
        User.id == 2,
        User.email == "setstamil@gmail.com"
    ).first()

    project = db.query(Project).filter(Project.id == 1).first()

    if not old_user or not new_user or not project:
        raise ValueError("Expected accounts or project were not found.")

    if project.owner_id != old_user.id:
        raise ValueError("Project ownership has changed. Transfer cancelled.")

    datasets = db.query(Dataset).filter(
        Dataset.project_id == project.id
    ).all()

    print("\nTRANSFER DETAILS")
    print("From:", old_user.email)
    print("To:", new_user.email)
    print("Project:", project.name)
    print("Project ID:", project.id)
    print("Datasets retained:", len(datasets))

    print("\nThis operation will transfer project ownership.")
    print("It will NOT delete either account or any dataset.")

    confirmation = input(
        "\nType TRANSFER OWNERSHIP to continue: "
    ).strip()

    if confirmation != "TRANSFER OWNERSHIP":
        print("Transfer cancelled. No changes made.")
        raise SystemExit(0)

    if not engine.url.database:
        raise ValueError("Could not determine database location.")

    database_path = Path(engine.url.database).resolve()

    if not database_path.is_file():
        raise FileNotFoundError("Database file not found.")

    backup_dir = Path("/workspaces/industria-backups")
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / f"industria-before-transfer-{timestamp}.db"

    if backup_path.exists():
        raise FileExistsError("Backup already exists. Transfer cancelled.")

    source = sqlite3.connect(str(database_path))
    backup = sqlite3.connect(str(backup_path))

    try:
        source.backup(backup)
    finally:
        backup.close()
        source.close()

    print("\nDatabase backup created:", backup_path)

    project.owner_id = new_user.id
    db.commit()

    db.refresh(project)

    print("\n========== TRANSFER SUCCESS ==========")
    print("Project:", project.name)
    print("New owner ID:", project.owner_id)
    print("New owner email:", new_user.email)
    print("Datasets retained:", len(datasets))
    print("Backup:", backup_path)

    violations = db.execute(
        __import__("sqlalchemy").text("PRAGMA foreign_key_check")
    ).fetchall()

    if violations:
        print("WARNING: Foreign key violations detected:", violations)
    else:
        print("Foreign key check: PASSED")

except SystemExit:
    db.rollback()
    raise

except Exception as exc:
    db.rollback()
    print("\nTRANSFER FAILED:", str(exc))

finally:
    db.close()
