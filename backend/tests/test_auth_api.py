from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.database.dependencies import get_db
from app.main import app
from app.models.user import User
from app.services.auth import hash_password


class FakeUserQuery:
    def __init__(self, user):
        self.user = user
        self.email_filter = None

    def filter(self, *expressions):
        for expression in expressions:
            right = getattr(expression, "right", None)
            value = getattr(right, "value", None)
            if isinstance(value, str):
                self.email_filter = value
        return self

    def first(self):
        if self.user and self.user.email.lower() == self.email_filter:
            return self.user
        return None


class FakeAuthDatabase:
    def __init__(self, user):
        self.user = user

    def query(self, _model):
        return FakeUserQuery(self.user)


@pytest.fixture
def auth_client():
    user = User(
        id=uuid4(),
        email="reader@example.com",
        password_hash=hash_password("valid-password-123"),
        is_admin=False,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db = FakeAuthDatabase(user)

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_login_returns_bearer_token_for_valid_credentials(auth_client):
    response = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "READER@example.com", "password": "valid-password-123"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["access_token"]
    assert payload["user"]["email"] == "reader@example.com"


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "reader@example.com", "password": "wrong-password"},
        {"email": "unknown@example.com", "password": "valid-password-123"},
    ],
)
def test_login_rejects_invalid_credentials_with_generic_error(auth_client, payload):
    response = auth_client.post("/api/v1/auth/login", json=payload)

    assert response.status_code == 401
    assert response.json()["detail"] == "Email or password is incorrect."


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "x", "password": "valid-password-123"},
        {"email": "reader@example.com", "password": ""},
        {"email": "reader@example.com", "password": "p" * 201},
        {"email": "reader@example.com"},
    ],
)
def test_login_validates_required_fields_and_length_limits(auth_client, payload):
    response = auth_client.post("/api/v1/auth/login", json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "reader@example.com", "password": "short"},
        {"email": "bad-email", "password": "valid-password-123"},
    ],
)
def test_registration_validates_password_and_email(auth_client, payload):
    response = auth_client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 422


def test_library_and_evaluation_require_login():
    with TestClient(app) as client:
        assert client.get("/api/v1/library/documents").status_code == 401
        assert client.post("/api/v1/evaluation/run").status_code == 401
        assert client.post("/api/v1/evaluation/run-refusal").status_code == 401
