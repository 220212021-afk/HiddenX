import pytest
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.follow import Follow
from app.models.notification import Notification, NotificationType
from app.models.user import User, UserRole, UserStatus


def make_user(user_id=1, anon_id=None):
    return User(
        id=user_id,
        anon_id=anon_id or f"kabut_senja{user_id}",
        email_enc="encrypted",
        email_hash=str(user_id).zfill(64),
        username_asli_enc="encrypted",
        password_hash="hashed",
        role=UserRole.user,
        status=UserStatus.active,
    )


class FollowSession:
    def __init__(self, follower, followed, follow=None):
        self.follower = follower
        self.followed = followed
        self.follow = follow
        self.scalar_results = [follower, followed, follow]
        self.added = []
        self.deleted = []
        self.commits = 0

    async def get(self, model, user_id):
        return self.follower if user_id == self.follower.id else None

    async def scalar(self, statement):
        return self.scalar_results.pop(0)

    def add(self, value):
        self.added.append(value)

    async def delete(self, value):
        self.deleted.append(value)

    async def commit(self):
        self.commits += 1


def auth_headers(user):
    token = create_access_token(user.id, user.anon_id, user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_follow_toggle_notifies_once_and_unfollows():
    follower = make_user()
    followed = make_user(2)
    existing_follow = Follow(follower_id=follower.id, followed_id=followed.id)
    session = FollowSession(follower, followed)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            followed_response = await client.post(
                f"/api/v1/users/{followed.anon_id}/follow",
                headers=auth_headers(follower),
            )
            session.scalar_results = [follower, followed, existing_follow]
            unfollowed_response = await client.post(
                f"/api/v1/users/{followed.anon_id}/follow",
                headers=auth_headers(follower),
            )
    finally:
        app.dependency_overrides.clear()

    assert followed_response.status_code == 200
    assert followed_response.json() == {"following": True}
    assert unfollowed_response.status_code == 200
    assert unfollowed_response.json() == {"following": False}
    assert len([item for item in session.added if isinstance(item, Follow)]) == 1
    notifications = [
        item for item in session.added if isinstance(item, Notification)
    ]
    assert len(notifications) == 1
    assert notifications[0].recipient_id == followed.id
    assert notifications[0].actor_id == follower.id
    assert notifications[0].type == NotificationType.follow
    assert session.deleted == [existing_follow]
    assert session.commits == 2


@pytest.mark.asyncio
async def test_follow_toggle_rejects_self_follow():
    user = make_user()
    session = FollowSession(user, user)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/users/{user.anon_id}/follow",
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SELF_FOLLOW"
    assert session.added == []
    assert session.commits == 0


@pytest.mark.asyncio
async def test_follow_toggle_rejects_unknown_user():
    follower = make_user()
    session = FollowSession(follower, None)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/users/unknown_anon_id/follow",
                headers=auth_headers(follower),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert session.added == []
    assert session.commits == 0
