from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.post import Post
from app.models.user import User, UserRole, UserStatus
from app.schemas.post import PostCreate


def make_user(user_id=1):
    return User(
        id=user_id,
        anon_id=f"kabut_senja{user_id}",
        email_enc="encrypted",
        email_hash=str(user_id).zfill(64),
        username_asli_enc="encrypted",
        password_hash="hashed",
        role=UserRole.user,
        status=UserStatus.active,
    )


class PostSession:
    def __init__(self, user=None, scalar_results=None):
        self.user = user or make_user()
        self.scalar_results = list(scalar_results or [])
        self.added = []
        self.commits = 0

    async def get(self, model, user_id):
        return self.user if user_id == self.user.id else None

    async def scalar(self, statement):
        if self.scalar_results:
            return self.scalar_results.pop(0)
        return None

    def add(self, value):
        self.added.append(value)

    async def commit(self):
        self.commits += 1

    async def refresh(self, post):
        post.id = 42
        post.created_at = datetime.now(timezone.utc)


def post_row(user_id=1, *, deleted_at=None, deleted_by=None):
    return Post(
        id=42,
        user_id=user_id,
        content="existing post",
        deleted_at=deleted_at,
        deleted_by=deleted_by,
    )


def test_post_schema_validates_content_image_and_post_type():
    with pytest.raises(ValidationError):
        PostCreate(content="x" * 281)
    with pytest.raises(ValidationError):
        PostCreate(content="   ")
    with pytest.raises(ValidationError):
        PostCreate(content="post", image_url="not-a-url")
    with pytest.raises(ValidationError):
        PostCreate(content="reply and repost", parent_id=1, repost_of_id=2)
    with pytest.raises(ValidationError):
        PostCreate(content=None, image_url="https://example.com/image.png")

    assert PostCreate(content="post").parent_id is None
    assert PostCreate(content="reply", parent_id=1).parent_id == 1
    assert PostCreate(content=None, repost_of_id=2).repost_of_id == 2
    assert PostCreate(content="quote", repost_of_id=2).content == "quote"


@pytest.mark.asyncio
async def test_create_post_endpoint_returns_201_and_validates_image_url():
    session = PostSession()

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/posts",
                json={
                    "content": "hello",
                    "image_url": "https://example.com/image.png",
                },
                headers={
                    "Authorization": (
                        f"Bearer {create_access_token(1, session.user.anon_id, 'user')}"
                    )
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["anon_id"] == session.user.anon_id
    assert response.json()["image_url"] == "https://example.com/image.png"
    assert response.json()["parent_id"] is None
    assert response.json()["repost_of_id"] is None
    assert session.added[0].user_id == session.user.id


@pytest.mark.asyncio
async def test_create_post_endpoint_returns_422_for_invalid_content():
    session = PostSession()

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/posts",
                json={"content": "x" * 281},
                headers={
                    "Authorization": (
                        f"Bearer {create_access_token(1, session.user.anon_id, 'user')}"
                    )
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_post_records_reply_and_repost_types():
    parent = post_row()
    original = post_row(user_id=2)
    session = PostSession(scalar_results=[parent, original, None])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {
                "Authorization": (
                    f"Bearer {create_access_token(1, session.user.anon_id, 'user')}"
                )
            }
            reply = await client.post(
                "/api/v1/posts",
                json={"content": "reply", "parent_id": parent.id},
                headers=headers,
            )
            repost = await client.post(
                "/api/v1/posts",
                json={"content": None, "repost_of_id": original.id},
                headers=headers,
            )
    finally:
        app.dependency_overrides.clear()

    assert reply.status_code == 201
    assert reply.json()["parent_id"] == parent.id
    assert reply.json()["repost_of_id"] is None
    assert repost.status_code == 201
    assert repost.json()["repost_of_id"] == original.id
    assert repost.json()["parent_id"] is None


@pytest.mark.asyncio
async def test_delete_post_is_owner_only_and_idempotent():
    deleted_post = post_row()
    session = PostSession(scalar_results=[deleted_post, deleted_post])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {
                "Authorization": (
                    f"Bearer {create_access_token(1, session.user.anon_id, 'user')}"
                )
            }
            first = await client.delete("/api/v1/posts/42", headers=headers)
            first_deleted_at = deleted_post.deleted_at
            first_deleted_by = deleted_post.deleted_by
            second = await client.delete("/api/v1/posts/42", headers=headers)
    finally:
        app.dependency_overrides.clear()

    assert first.status_code == 204
    assert second.status_code == 204
    assert deleted_post.deleted_at == first_deleted_at
    assert deleted_post.deleted_by == first_deleted_by == session.user.id
    assert session.commits == 1


@pytest.mark.asyncio
async def test_delete_post_rejects_non_owner():
    post = post_row(user_id=2)
    session = PostSession(scalar_results=[post])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.delete(
                "/api/v1/posts/42",
                headers={
                    "Authorization": (
                        f"Bearer {create_access_token(1, session.user.anon_id, 'user')}"
                    )
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    assert post.deleted_at is None
    assert session.commits == 0
