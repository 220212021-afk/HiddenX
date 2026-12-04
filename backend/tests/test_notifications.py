from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.notification import Notification, NotificationType
from app.models.user import User, UserRole, UserStatus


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


def make_notification(user_id=1):
    return Notification(
        id=7,
        recipient_id=user_id,
        actor_id=2,
        type=NotificationType.like,
        post_id=42,
        report_id=None,
        message=None,
        is_read=False,
        read_at=None,
        created_at=datetime.now(timezone.utc),
    )


class Rows:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self):
        return self

    def all(self):
        return self.rows


class NotificationSession:
    def __init__(self, user, rows=None, notification=None):
        self.user = user
        self.rows = rows or []
        self.notification = notification
        self.statement = None
        self.commits = 0

    async def get(self, model, user_id):
        return self.user if user_id == self.user.id else None

    async def execute(self, statement):
        self.statement = statement
        return Rows(self.rows)

    async def scalar(self, statement):
        self.statement = statement
        return self.notification

    async def commit(self):
        self.commits += 1

    async def refresh(self, notification):
        return None


def auth_headers(user):
    token = create_access_token(user.id, user.anon_id, user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_notifications_list_unread_for_current_user():
    user = make_user()
    notification = make_notification(user.id)
    session = NotificationSession(user, [notification])

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/api/v1/notifications?unread_only=true",
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["items"][0]["id"] == notification.id
    assert response.json()["items"][0]["is_read"] is False
    assert "notifications.is_read IS false" in str(session.statement)


@pytest.mark.asyncio
async def test_notification_can_be_marked_read():
    user = make_user()
    notification = make_notification(user.id)
    session = NotificationSession(user, notification=notification)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.patch(
                "/api/v1/notifications/7",
                json={"is_read": True},
                headers=auth_headers(user),
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["is_read"] is True
    assert notification.read_at is not None
    assert session.commits == 1
