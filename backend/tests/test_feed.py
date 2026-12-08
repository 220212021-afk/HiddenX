from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects import postgresql

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.post import Post
from app.models.user import User, UserRole, UserStatus


def make_user():
    return User(
        id=1,
        anon_id="kabut_senja1",
        email_enc="encrypted",
        email_hash="1".zfill(64),
        username_asli_enc="encrypted",
        password_hash="hashed",
        role=UserRole.user,
        status=UserStatus.active,
    )


def make_post(post_id, created_at, user_id=2):
    return Post(
        id=post_id,
        user_id=user_id,
        content=f"post {post_id}",
        image_url=None,
        parent_id=None,
        repost_of_id=None,
        deleted_at=None,
        created_at=created_at,
    )


class FeedResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FeedSession:
    def __init__(self, rows):
        self.user = make_user()
        self.rows = rows
        self.statement = None

    async def get(self, model, user_id):
        return self.user if user_id == self.user.id else None

    async def execute(self, statement):
        self.statement = statement
        return FeedResult(self.rows)


@pytest.mark.asyncio
async def test_feed_returns_newest_posts_and_stable_offset_page():
    user = make_user()
    now = datetime.now(timezone.utc)
    session = FeedSession(
        [
            (make_post(9, now, user_id=user.id), user.anon_id),
            (make_post(8, now), "anon_eight"),
            (make_post(7, now), "anon_seven"),
        ]
    )

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/v1/posts/feed?limit=2&offset=4",
                headers={
                    "Authorization": (
                        f"Bearer {create_access_token(user.id, user.anon_id, 'user')}"
                    )
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [9, 8]
    assert response.json()["items"][0]["anon_id"] == user.anon_id
    assert response.json()["has_more"] is True
    assert response.json()["next_offset"] == 6
    sql = str(
        session.statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "posts.user_id = 1 OR posts.user_id IN (SELECT follows.followed_id" in sql
    assert "follows.follower_id = 1" in sql
    assert "posts.deleted_at IS NULL" in sql
    assert "ORDER BY posts.created_at DESC, posts.id DESC" in sql


@pytest.mark.asyncio
async def test_feed_rejects_invalid_pagination():
    user = make_user()
    session = FeedSession([])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/v1/posts/feed?limit=0",
                headers={
                    "Authorization": (
                        f"Bearer {create_access_token(user.id, user.anon_id, 'user')}"
                    )
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
