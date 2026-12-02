import hashlib

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.exceptions import (
    ForbiddenError,
    UnauthorizedError,
)
from app.core.security import (
    decode_access_token,
    decode_refresh_token,
    hash_password,
)
from app.db.session import get_db
from app.main import app
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole, UserStatus
from app.schemas.auth import LoginIn
from app.services import auth_service


class LoginSession:
    def __init__(self, user):
        self.user = user
        self.result = user
        self.added = []
        self.commits = 0

    async def scalar(self, statement):
        return self.result

    def add(self, value):
        self.added.append(value)

    async def commit(self):
        self.commits += 1

    async def refresh(self, value):
        return None


def make_user(password="password123", status=UserStatus.active):
    user = User(
        id=1,
        anon_id="kabut_senja92",
        email_enc="encrypted",
        email_hash="0" * 64,
        username_asli_enc="encrypted",
        password_hash=hash_password(password),
        role=UserRole.user,
        status=status,
    )
    return user


@pytest.mark.asyncio
async def test_login_returns_access_and_persisted_refresh_tokens():
    user = make_user()
    session = LoginSession(user)

    access, refresh, expires_at = await auth_service.login(
        session, LoginIn(email="alice@example.com", password="password123")
    )

    access_payload = decode_access_token(access)
    refresh_payload = decode_refresh_token(refresh)
    assert access_payload["sub"] == "1"
    assert access_payload["anon_id"] == "kabut_senja92"
    assert access_payload["type"] == "access"
    assert refresh_payload["sub"] == "1"
    assert refresh_payload["type"] == "refresh"

    refresh_row = next(
        item for item in session.added if isinstance(item, RefreshToken)
    )
    assert refresh_row.token_hash == hashlib.sha256(refresh.encode()).hexdigest()
    assert refresh_row.user_id == user.id
    assert refresh_row.expires_at == expires_at
    assert session.commits == 1


@pytest.mark.asyncio
async def test_login_rejects_wrong_password_and_tracks_failures():
    user = make_user()
    session = LoginSession(user)

    with pytest.raises(UnauthorizedError) as exc:
        await auth_service.login(
            session, LoginIn(email="alice@example.com", password="wrongpassword")
        )

    assert exc.value.code == "INVALID_CREDENTIALS"
    assert session.commits == 0


@pytest.mark.asyncio
async def test_login_unknown_account_uses_same_credentials_error():
    session = LoginSession(None)

    with pytest.raises(UnauthorizedError) as exc:
        await auth_service.login(
            session, LoginIn(email="missing@example.com", password="password123")
        )

    assert exc.value.code == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_login_rejects_suspended_account():
    user = make_user(status=UserStatus.suspended)
    session = LoginSession(user)

    with pytest.raises(ForbiddenError) as exc:
        await auth_service.login(
            session, LoginIn(email="alice@example.com", password="password123")
        )

    assert exc.value.code == "ACCOUNT_SUSPENDED"


@pytest.mark.asyncio
async def test_login_endpoint_returns_both_tokens():
    user = make_user()
    session = LoginSession(user)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": "alice@example.com",
                    "password": "password123",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
