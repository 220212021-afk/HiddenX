import pytest
from datetime import datetime, timezone
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.crypto import decrypt
from app.core.exceptions import ConflictError
from app.db.session import get_db
from app.main import app
from app.models.user import UserRole, UserStatus
from app.schemas.auth import RegisterIn
from app.services import auth_service


class FakeSession:
    def __init__(self, scalar_results=None, commit_error=None):
        self.scalar_results = list(scalar_results or [])
        self.commit_error = commit_error
        self.commits = 0
        self.rollbacks = 0
        self.added = None

    def add(self, user):
        self.added = user

    async def scalar(self, statement):
        if not self.scalar_results:
            return None
        return self.scalar_results.pop(0)

    async def commit(self):
        self.commits += 1
        if self.commit_error is not None:
            error = self.commit_error
            self.commit_error = None
            raise error

    async def rollback(self):
        self.rollbacks += 1

    async def refresh(self, user):
        user.role = UserRole.user
        user.status = UserStatus.active
        user.created_at = datetime.now(timezone.utc)
        return None


def test_registration_schema_requires_username_and_validates_lengths():
    with pytest.raises(ValidationError):
        RegisterIn(email="alice@example.com", password="password123")

    with pytest.raises(ValidationError):
        RegisterIn(email="alice@example.com", username="  ab  ", password="password123")

    data = RegisterIn(
        email=" Alice@Example.com ",
        username="  alice  ",
        password="password123",
    )
    assert data.username == "alice"


@pytest.mark.asyncio
async def test_registration_encrypts_identity_and_returns_public_model(monkeypatch):
    session = FakeSession(scalar_results=[None, None])
    monkeypatch.setattr(
        auth_service, "generate_anon_id", lambda: "kabut_senja92"
    )

    data = RegisterIn(
        email=" Alice@Example.com ",
        username="alice",
        password="password123",
    )
    user = await auth_service.register(session, data)

    assert user.anon_id == "kabut_senja92"
    assert decrypt(user.email_enc) == "alice@example.com"
    assert decrypt(user.username_asli_enc) == "alice"
    assert session.added is user
    assert session.commits == 1


@pytest.mark.asyncio
async def test_registration_rejects_duplicate_email():
    session = FakeSession(scalar_results=[42])

    data = RegisterIn(
        email="alice@example.com",
        username="alice",
        password="password123",
    )

    with pytest.raises(ConflictError) as exc:
        await auth_service.register(session, data)

    assert exc.value.code == "EMAIL_TAKEN"


@pytest.mark.asyncio
async def test_registration_retries_anon_id_after_database_collision(monkeypatch):
    session = FakeSession(
        scalar_results=[None, None, None, None],
        commit_error=IntegrityError("insert", {}, Exception("collision")),
    )
    anon_ids = iter(["kabut_senja92", "fajar_bulan01"])
    monkeypatch.setattr(auth_service, "generate_anon_id", lambda: next(anon_ids))

    data = RegisterIn(
        email="alice@example.com",
        username="alice",
        password="password123",
    )
    user = await auth_service.register(session, data)

    assert user.anon_id == "fajar_bulan01"
    assert session.rollbacks == 1
    assert session.commits == 2


@pytest.mark.asyncio
async def test_registration_endpoint_returns_public_201(monkeypatch):
    session = FakeSession(scalar_results=[None, None])
    monkeypatch.setattr(
        auth_service, "generate_anon_id", lambda: "kabut_senja92"
    )

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": "alice@example.com",
                    "username": "alice",
                    "password": "password123",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["anon_id"] == "kabut_senja92"
    assert "email" not in body
    assert "username" not in body
