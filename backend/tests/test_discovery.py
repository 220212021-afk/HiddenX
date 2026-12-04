from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects import postgresql

from app.db.session import get_db
from app.main import app
from app.models.post import Post


class Result:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class DiscoverySession:
    def __init__(self, rows):
        self.rows = rows
        self.statement = None

    async def execute(self, statement):
        self.statement = statement
        return Result(self.rows)


def make_post(post_id):
    return Post(
        id=post_id,
        user_id=2,
        content=f"result {post_id}",
        image_url=None,
        parent_id=None,
        repost_of_id=None,
        deleted_at=None,
        created_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_trending_uses_active_recent_links_and_paginates():
    now = datetime.now(timezone.utc)
    session = DiscoverySession(
        [
            ("python", 8, now),
            ("fastapi", 6, now),
            ("sqlalchemy", 4, now),
        ]
    )

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/trending?limit=2")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert [item["tag"] for item in response.json()["items"]] == [
        "python",
        "fastapi",
    ]
    assert response.json()["has_more"] is True
    assert response.json()["next_offset"] == 2
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "INTERVAL '24 hours'" in sql
    assert "posts.deleted_at IS NULL" in sql
    assert "ORDER BY count(post_hashtags.post_id) DESC" in sql


@pytest.mark.asyncio
async def test_search_escapes_like_wildcards():
    session = DiscoverySession([(make_post(9), "anon_nine")])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/v1/search",
                params={"q": r"100%_safe"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["items"][0]["anon_id"] == "anon_nine"
    statement = session.statement.compile(dialect=postgresql.dialect())
    assert any("100\\%\\_safe" in str(value) for value in statement.params.values())
    assert "ESCAPE" in str(statement)


@pytest.mark.asyncio
async def test_search_supports_normalized_hashtag_lookup():
    session = DiscoverySession([(make_post(3), "anon_three")])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/search?q=%23PyThOn")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["items"][0]["id"] == 3
    statement = session.statement.compile(dialect=postgresql.dialect())
    assert "hashtags.tag =" in str(statement)
    assert "python" in statement.params.values()
