from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects import postgresql

from app.db.session import get_db
from app.main import app
from app.models.post import Post
from app.models.user import User, UserRole, UserStatus


def make_user():
    return User(
        id=1,
        anon_id="kabut_senja1",
        email_enc="PRIVATE_EMAIL_ENCRYPTED",
        email_hash="1".zfill(64),
        username_asli_enc="PRIVATE_USERNAME_ENCRYPTED",
        password_hash="hashed",
        role=UserRole.user,
        status=UserStatus.active,
        bio="Public bio",
        avatar_url="https://example.com/avatar.png",
    )


def make_post(post_id):
    return Post(
        id=post_id,
        user_id=1,
        content=f"post {post_id}",
        image_url=None,
        parent_id=None,
        repost_of_id=None,
        deleted_at=None,
        created_at=datetime.now(timezone.utc),
    )


class ProfileResult:
    def __init__(self, *, profile=None, posts=None):
        self.profile = profile
        self.posts = posts or []

    def one_or_none(self):
        return self.profile

    def scalars(self):
        return self

    def all(self):
        return self.posts


class ProfileSession:
    def __init__(self, profile_result, posts):
        self.results = [
            profile_result,
            ProfileResult(posts=posts),
        ]
        self.statements = []

    async def execute(self, statement):
        self.statements.append(statement)
        return self.results.pop(0)


@pytest.mark.asyncio
async def test_public_profile_exposes_only_public_fields_and_active_posts():
    user = make_user()
    session = ProfileSession(
        ProfileResult(
            profile=(
                user.id,
                user.anon_id,
                user.bio,
                user.avatar_url,
                5,
                3,
                10,
            )
        ),
        [make_post(9), make_post(8), make_post(7)],
    )

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/v1/users/kabut_senja1?limit=2&offset=0"
            )
    finally:
        app.dependency_overrides.clear()

    body = response.json()
    assert response.status_code == 200
    assert body["anon_id"] == user.anon_id
    assert body["bio"] == "Public bio"
    assert body["avatar_url"] == "https://example.com/avatar.png"
    assert body["followers_count"] == 5
    assert body["following_count"] == 3
    assert body["posts_count"] == 10
    assert [post["id"] for post in body["posts"]] == [9, 8]
    assert body["has_more"] is True
    assert body["next_offset"] == 2
    assert "PRIVATE_EMAIL_ENCRYPTED" not in response.text
    assert "PRIVATE_USERNAME_ENCRYPTED" not in response.text
    assert "email_hash" not in response.text
    assert "password_hash" not in response.text
    profile_sql = str(session.statements[0].compile(dialect=postgresql.dialect()))
    assert "email_enc" not in profile_sql
    assert "username_asli_enc" not in profile_sql
    assert "password_hash" not in profile_sql
    posts_sql = str(session.statements[1].compile(dialect=postgresql.dialect()))
    assert "posts.deleted_at IS NULL" in posts_sql
    assert "ORDER BY posts.created_at DESC, posts.id DESC" in posts_sql


@pytest.mark.asyncio
async def test_public_profile_is_open_and_returns_404_for_missing_profile():
    session = ProfileSession(ProfileResult(profile=None), [])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/users/missing_anon_id")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_public_profile_rejects_invalid_pagination():
    session = ProfileSession(ProfileResult(profile=None), [])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/v1/users/kabut_senja1?limit=0"
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
