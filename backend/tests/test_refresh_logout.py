import hashlib
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
)
from app.db.session import get_db
from app.main import app
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole, UserStatus
from app.services import auth_service


def make_user():
    return User(
        id=1,
        anon_id="kabut_senja92",
        email_enc="encrypted",
        email_hash="0" * 64,
        username_asli_enc="encrypted",
        password_hash=hash_password("password123"),
        role=UserRole.user,
        status=UserStatus.active,
    )


class TokenSession:
    def __init__(self, token, user=None):
        self.token = token
        self.user = user or make_user()
        self.added = []
        self.commits = 0

    async def scalar(self, statement):
        return self.token

    async def get(self, model, user_id):
        return self.user if user_id == self.user.id else None

    def add(self, value):
        self.added.append(value)

    async def flush(self):
        self.added[-1].id = 2

    async def commit(self):
        self.commits += 1


def make_refresh_token_row(refresh_token, *, revoked_at=None):
    payload = decode_refresh_token(refresh_token)
    return RefreshToken(
        id=1,
        user_id=int(payload["sub"]),
        token_hash=hashlib.sha256(refresh_token.encode()).hexdigest(),
        expires_at=datetime.fromtimestamp(payload["exp"], timezone.utc),
        revoked_at=revoked_at,
    )


@pytest.mark.asyncio
async def test_refresh_rotates_and_links_tokens():
    refresh_token, _ = create_refresh_token(1)
    old_row = make_refresh_token_row(refresh_token)
    session = TokenSession(old_row)

    access, replacement_token, _ = await auth_service.refresh(session, refresh_token)

    replacement = session.added[0]
    assert decode_access_token(access)["sub"] == "1"
    assert decode_refresh_token(replacement_token)["sub"] == "1"
    assert old_row.revoked_at is not None
    assert old_row.replaced_by_id == replacement.id == 2
    assert replacement.token_hash == hashlib.sha256(
        replacement_token.encode()
    ).hexdigest()
    assert replacement.user_id == 1
    assert session.commits == 1


@pytest.mark.asyncio
async def test_refresh_rejects_reused_token():
    refresh_token, _ = create_refresh_token(1)
    old_row = make_refresh_token_row(refresh_token, revoked_at=datetime.now(timezone.utc))
    session = TokenSession(old_row)

    with pytest.raises(UnauthorizedError) as exc:
        await auth_service.refresh(session, refresh_token)

    assert exc.value.code == "INVALID_REFRESH_TOKEN"
    assert session.commits == 0


@pytest.mark.asyncio
async def test_logout_revokes_token_and_repeated_logout_is_idempotent():
    refresh_token, _ = create_refresh_token(1)
    token_row = make_refresh_token_row(refresh_token)
    session = TokenSession(token_row)

    await auth_service.logout(session, 1, refresh_token)
    first_revocation = token_row.revoked_at
    await auth_service.logout(session, 1, refresh_token)

    assert first_revocation is not None
    assert token_row.revoked_at == first_revocation
    assert session.commits == 1


@pytest.mark.asyncio
async def test_refresh_endpoint_returns_rotated_tokens():
    refresh_token, _ = create_refresh_token(1)
    session = TokenSession(make_refresh_token_row(refresh_token))

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": refresh_token},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["refresh_token"] != refresh_token


@pytest.mark.asyncio
async def test_logout_endpoint_requires_access_token_and_returns_no_content():
    refresh_token, _ = create_refresh_token(1)
    session = TokenSession(make_refresh_token_row(refresh_token))
    user = session.user
    access_token = create_access_token(user.id, user.anon_id, user.role.value)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            missing_auth = await client.post(
                "/api/v1/auth/logout",
                json={"refresh_token": refresh_token},
            )
            response = await client.post(
                "/api/v1/auth/logout",
                json={"refresh_token": refresh_token},
                headers={"Authorization": f"Bearer {access_token}"},
            )
    finally:
        app.dependency_overrides.clear()

    assert missing_auth.status_code == 401
    assert response.status_code == 204
