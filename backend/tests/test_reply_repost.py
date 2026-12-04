from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.notification import Notification, NotificationType
from app.models.post import Post
from app.models.user import User, UserRole, UserStatus
from app.schemas.post import ReplyCreate, RepostCreate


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


def make_post(user_id=2, *, parent_id=None):
    return Post(
        id=42,
        user_id=user_id,
        content="root post",
        parent_id=parent_id,
        deleted_at=None,
    )


class PostActionSession:
    def __init__(self, user=None, scalar_results=None, users=None):
        self.user = user or make_user()
        self.scalar_results = list(scalar_results or [])
        self.users = {self.user.id: self.user, **(users or {})}
        self.added = []
        self.commits = 0

    async def get(self, model, user_id):
        return self.users.get(user_id)

    async def scalar(self, statement):
        if self.scalar_results:
            return self.scalar_results.pop(0)
        return None

    def add(self, value):
        self.added.append(value)

    async def commit(self):
        self.commits += 1

    async def refresh(self, post):
        post.id = 99
        post.created_at = datetime.now(timezone.utc)


def auth_headers(user):
    token = create_access_token(user.id, user.anon_id, user.role.value)
    return {"Authorization": f"Bearer {token}"}


def test_reply_and_repost_schemas_preserve_post_constraints():
    with pytest.raises(ValidationError):
        ReplyCreate(content=" " * 2)
    with pytest.raises(ValidationError):
        ReplyCreate(content="x" * 281)
    with pytest.raises(ValidationError):
        RepostCreate(content=" ")
    with pytest.raises(ValidationError):
        RepostCreate(image_url="https://example.com/image.png")

    assert RepostCreate().content is None
    assert RepostCreate(content="quote").content == "quote"


@pytest.mark.asyncio
async def test_reply_returns_root_thread_context():
    user = make_user()
    root = make_post(user_id=user.id)
    session = PostActionSession(user, [root])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/posts/42/reply",
                json={"content": "reply"},
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["parent_id"] == root.id
    assert response.json()["thread_context"] == {
        "root_post_id": root.id,
        "root_anon_id": user.anon_id,
        "root_content": root.content,
        "depth": 1,
    }


@pytest.mark.asyncio
async def test_reply_notifies_root_author():
    user = make_user()
    root_author = make_user(2)
    root = make_post(user_id=root_author.id)
    session = PostActionSession(user, [root], {root_author.id: root_author})

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/posts/42/reply",
                json={"content": "reply"},
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    notifications = [
        item for item in session.added if isinstance(item, Notification)
    ]
    assert response.status_code == 201
    assert len(notifications) == 1
    assert notifications[0].type == NotificationType.reply
    assert notifications[0].recipient_id == root_author.id
    assert notifications[0].actor_id == user.id


@pytest.mark.asyncio
async def test_reply_rejects_nested_replies():
    user = make_user()
    reply = make_post(user_id=2, parent_id=10)
    session = PostActionSession(user, [reply])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/posts/42/reply",
                json={"content": "nested reply"},
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "REPLY_DEPTH_EXCEEDED"
    assert session.commits == 0


@pytest.mark.asyncio
async def test_repost_endpoint_supports_pure_and_quote_reposts():
    user = make_user()
    original = make_post()
    session = PostActionSession(user, [original, None, original])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            pure_repost = await client.post(
                "/api/v1/posts/42/repost",
                json={},
                headers=auth_headers(user),
            )
            quote_post = await client.post(
                "/api/v1/posts/42/repost",
                json={"content": "My comment"},
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert pure_repost.status_code == 201
    assert pure_repost.json()["content"] is None
    assert pure_repost.json()["repost_of_id"] == original.id
    assert quote_post.status_code == 201
    assert quote_post.json()["content"] == "My comment"
    assert quote_post.json()["repost_of_id"] == original.id
    notifications = [
        item for item in session.added if isinstance(item, Notification)
    ]
    assert len(notifications) == 2
    assert all(item.type == NotificationType.repost for item in notifications)
    assert all(item.recipient_id == original.user_id for item in notifications)
    assert session.commits == 2


@pytest.mark.asyncio
async def test_duplicate_active_pure_repost_returns_conflict():
    user = make_user()
    original = make_post()
    session = PostActionSession(user, [original, 88])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/posts/42/repost",
                json={},
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DUPLICATE_REPOST"
    assert session.commits == 0


@pytest.mark.asyncio
async def test_repost_requires_active_target():
    user = make_user()
    session = PostActionSession(user, [None])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/posts/42/repost",
                json={},
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert session.commits == 0
