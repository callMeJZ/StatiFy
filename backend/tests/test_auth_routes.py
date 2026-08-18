from uuid import uuid4

from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user, get_verified_claims
from app.auth.authorization import get_owned_dataset
from app.main import app
from app.models import Dataset, User


def test_protected_route_rejects_missing_token():
    with TestClient(app) as client:
        response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_authenticated_user_mapping_uses_verified_subject():
    subject = str(uuid4())

    class FakeDb:
        def __init__(self):
            self.user = None

        def scalar(self, _query):
            return self.user

        def add(self, user):
            self.user = user

        def commit(self):
            pass

        def refresh(self, user):
            pass

    db = FakeDb()
    user = get_current_user({"sub": subject, "email": "researcher@example.com"}, db)
    assert user.supabase_user_id == subject
    assert user.email == "researcher@example.com"


def test_authenticated_route_returns_mapped_user():
    user = User(id=uuid4(), supabase_user_id=str(uuid4()), email="researcher@example.com")
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        with TestClient(app) as client:
            response = client.get("/api/auth/me")
        assert response.status_code == 200
        assert response.json()["email"] == "researcher@example.com"
    finally:
        app.dependency_overrides.clear()


def test_owned_dataset_dependency_filters_by_authenticated_owner():
    owner = User(id=uuid4(), supabase_user_id=str(uuid4()))
    dataset = Dataset(id=uuid4(), owner_id=owner.id, name="owned", source_type="manual")

    class FakeDb:
        def scalar(self, _query):
            return dataset

    assert get_owned_dataset(dataset.id, owner, FakeDb()) is dataset
