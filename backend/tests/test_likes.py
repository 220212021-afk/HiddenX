import pytest
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.notification import Notification, NotificationType
from app.models.post import Post
from app.models.user import User, UserRole, UserStatus
from app.services import social_service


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


def make_post(user_id=2):
    return Post(
        id=42,
        user_id=user_id,
        content="post",
        deleted_at=None,
    )


class LikeSession:
    def __init__(self, user=None, scalar_results=None):
        self.user = user or make_user()
        self.scalar_results = list(scalar_results or [])
        self.scalar_statements = []
        self.added = []
        self.executed = []
        self.commits = 0

    async def get(self, model, user_id):
        return self.user if user_id == self.user.id else None

    async def scalar(self, statement):
        self.scalar_statements.append(statement)
        return self.scalar_results.pop(0)

    async def execute(self, statement):
        self.executed.append(statement)

    def add(self, value):
        self.added.append(value)

    async def commit(self):
        self.commits += 1


@pytest.mark.asyncio
async def test_like_is_idempotent_counts_and_notifies_only_on_new_like():
    user = make_user()
    post = make_post()
    session = LikeSession(user, [post, user.id, 1])

    result = await social_service.like_post(session, user, post.id)

    assert result.liked is True
    assert result.like_count == 1
    assert len(session.added) == 1
    notification = session.added[0]
    assert isinstance(notification, Notification)
    assert notification.recipient_id == post.user_id
    assert notification.actor_id == user.id
    assert notification.type == NotificationType.like
    assert notification.post_id == post.id
    assert "ON CONFLICT" in str(session.scalar_statements[1])


@pytest.mark.asyncio
async def test_duplicate_like_does_not_duplicate_notification():
    user = make_user()
    post = make_post()
    session = LikeSession(user, [post, None, 1])

    result = await social_service.like_post(session, user, post.id)

    assert result.liked is True
    assert result.like_count == 1
    assert session.added == []
    assert session.commits == 1


@pytest.mark.asyncio
async def test_self_like_does_not_notify():
    user = make_user()
    post = make_post(user_id=user.id)
    session = LikeSession(user, [post, user.id, 1])

    result = await social_service.like_post(session, user, post.id)

    assert result.liked is True
    assert session.added == []


@pytest.mark.asyncio
async def test_unlike_is_idempotent_and_returns_updated_count():
    user = make_user()
    post = make_post()
    session = LikeSession(user, [post, 0])

    result = await social_service.unlike_post(session, user, post.id)

    assert result.liked is False
    assert result.like_count == 0
    assert len(session.executed) == 1
    assert session.commits == 1


@pytest.mark.asyncio
async def test_like_endpoints_return_like_state():
    user = make_user()
    post = make_post()
    session = LikeSession(user, [post, user.id, 1, post, 0])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {
                "Authorization": (
                    f"Bearer {create_access_token(user.id, user.anon_id, 'user')}"
                )
            }
            liked = await client.post("/api/v1/posts/42/like", headers=headers)
            unliked = await client.delete("/api/v1/posts/42/like", headers=headers)
    finally:
        app.dependency_overrides.clear()

    assert liked.status_code == 200
    assert liked.json() == {"liked": True, "like_count": 1}
    assert unliked.status_code == 200
    assert unliked.json() == {"liked": False, "like_count": 0}
    assert len(session.added) == 1
    assert session.commits == 2
