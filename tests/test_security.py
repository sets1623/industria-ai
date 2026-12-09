import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database.base import Base
from app.database.session import get_db
from app.core.security import create_access_token
from app.core.rate_limit import reset_rate_limits
from app.models.user import User
from app.models.project import Project
from app.models.dataset import Dataset
from app.services import upload_service


@pytest.fixture
def security_environment(tmp_path, monkeypatch):
    reset_rate_limits()
    database_path = tmp_path / "security_test.db"

    test_engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=test_engine)

    TestSession = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setattr(upload_service, "UPLOAD_DIR", upload_dir)

    db = TestSession()

    user_a = User(
        email="usera@test.local",
        full_name="User A",
        hashed_password="test-hash-a",
    )
    user_b = User(
        email="userb@test.local",
        full_name="User B",
        hashed_password="test-hash-b",
    )

    db.add_all([user_a, user_b])
    db.commit()
    db.refresh(user_a)
    db.refresh(user_b)

    project_a = Project(
        owner_id=user_a.id,
        name="User A Project",
        industry="Manufacturing",
        description="Private test project A",
    )
    project_b = Project(
        owner_id=user_b.id,
        name="User B Project",
        industry="Energy",
        description="Private test project B",
    )

    db.add_all([project_a, project_b])
    db.commit()
    db.refresh(project_a)
    db.refresh(project_b)

    dataset_a = Dataset(
        project_id=project_a.id,
        name="User A Dataset",
        original_filename="a.csv",
        stored_filename="user_a.csv",
        data_type="sensor_data",
        content_type="text/csv",
        file_size=10,
        description="Private dataset A",
    )
    dataset_b = Dataset(
        project_id=project_b.id,
        name="User B Dataset",
        original_filename="b.csv",
        stored_filename="user_b.csv",
        data_type="sensor_data",
        content_type="text/csv",
        file_size=10,
        description="Private dataset B",
    )

    db.add_all([dataset_a, dataset_b])
    db.commit()
    db.refresh(dataset_a)
    db.refresh(dataset_b)

    ids = {
        "user_a": user_a.id,
        "user_b": user_b.id,
        "project_a": project_a.id,
        "project_b": project_b.id,
        "dataset_a": dataset_a.id,
        "dataset_b": dataset_b.id,
    }

    db.close()

    client = TestClient(app)

    def auth(user_id):
        token = create_access_token(subject=str(user_id))
        return {"Authorization": f"Bearer {token}"}

    yield {
        "client": client,
        "ids": ids,
        "auth": auth,
        "upload_dir": upload_dir,
    }

    app.dependency_overrides.clear()
    test_engine.dispose()


def test_datasets_require_authentication(security_environment):
    client = security_environment["client"]

    response = client.get("/api/v1/datasets/")

    assert response.status_code == 401


def test_user_sees_only_own_datasets(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.get(
        "/api/v1/datasets/",
        headers=auth(ids["user_a"]),
    )

    assert response.status_code == 200

    returned_ids = [item["id"] for item in response.json()]

    assert ids["dataset_a"] in returned_ids
    assert ids["dataset_b"] not in returned_ids


def test_user_cannot_download_another_users_dataset(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.get(
        f"/api/v1/datasets/{ids['dataset_a']}/download",
        headers=auth(ids["user_b"]),
    )

    assert response.status_code == 404


def test_user_cannot_delete_another_users_dataset(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.delete(
        f"/api/v1/datasets/{ids['dataset_a']}",
        headers=auth(ids["user_b"]),
    )

    assert response.status_code == 404

    db = next(
        iter(
            app.dependency_overrides[get_db]()
        )
    )
    try:
        dataset = db.query(Dataset).filter(
            Dataset.id == ids["dataset_a"]
        ).first()
        assert dataset is not None
    finally:
        db.close()


def test_user_cannot_upload_to_another_users_project(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.post(
        "/api/v1/datasets/",
        headers=auth(ids["user_b"]),
        data={
            "project_id": ids["project_a"],
            "name": "Unauthorized upload",
            "description": "Must be rejected",
        },
        files={
            "file": ("test.csv", b"sensor,value\nA,10\n", "text/csv")
        },
    )

    assert response.status_code == 404
    assert list(security_environment["upload_dir"].iterdir()) == []


def test_user_can_access_own_dataset(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.get(
        "/api/v1/datasets/",
        headers=auth(ids["user_a"]),
    )

    assert response.status_code == 200

    returned_ids = [item["id"] for item in response.json()]

    assert ids["dataset_a"] in returned_ids


def test_annotations_require_authentication(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]

    response = client.get(
        "/api/v1/annotations/",
        params={"dataset_id": ids["dataset_a"]},
    )

    assert response.status_code == 401


def test_user_cannot_view_another_users_annotations(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.get(
        "/api/v1/annotations/",
        params={"dataset_id": ids["dataset_a"]},
        headers=auth(ids["user_b"]),
    )

    assert response.status_code == 404


def test_user_cannot_create_annotation_for_another_users_dataset(
    security_environment,
):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.post(
        "/api/v1/annotations/",
        headers=auth(ids["user_b"]),
        json={
            "dataset_id": ids["dataset_a"],
            "class_name": "defect",
            "x_min": 0.1,
            "y_min": 0.1,
            "x_max": 0.5,
            "y_max": 0.5,
        },
    )

    assert response.status_code == 404


def test_user_cannot_delete_another_users_annotation(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    created = client.post(
        "/api/v1/annotations/",
        headers=auth(ids["user_a"]),
        json={
            "dataset_id": ids["dataset_a"],
            "class_name": "defect",
            "x_min": 0.1,
            "y_min": 0.1,
            "x_max": 0.5,
            "y_max": 0.5,
        },
    )

    assert created.status_code == 201
    annotation_id = created.json()["id"]

    response = client.delete(
        f"/api/v1/annotations/{annotation_id}",
        headers=auth(ids["user_b"]),
    )

    assert response.status_code == 404


def test_user_cannot_export_another_users_yolo_annotations(
    security_environment,
):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    response = client.get(
        f"/api/v1/annotations/export/yolo/{ids['dataset_a']}",
        headers=auth(ids["user_b"]),
    )

    assert response.status_code == 404


def test_owner_can_create_and_view_own_annotation(security_environment):
    client = security_environment["client"]
    ids = security_environment["ids"]
    auth = security_environment["auth"]

    created = client.post(
        "/api/v1/annotations/",
        headers=auth(ids["user_a"]),
        json={
            "dataset_id": ids["dataset_a"],
            "class_name": "defect",
            "x_min": 0.1,
            "y_min": 0.1,
            "x_max": 0.5,
            "y_max": 0.5,
        },
    )

    assert created.status_code == 201

    response = client.get(
        "/api/v1/annotations/",
        params={"dataset_id": ids["dataset_a"]},
        headers=auth(ids["user_a"]),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["class_name"] == "defect"

