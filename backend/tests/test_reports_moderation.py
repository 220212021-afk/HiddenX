from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.core.exceptions import ConflictError
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app
from app.models.notification import Notification, NotificationType
from app.models.post import Post
from app.models.report import (
    ModerationAction,
    Report,
    ReportCategory,
    ReportStatus,
)
from app.models.user import User, UserRole, UserStatus
from app.schemas.social import ReportCreate, ReportModerationIn
from app.services import report_service


def make_user(user_id=1, role=UserRole.user):
    return User(
        id=user_id,
        anon_id=f"kabut_senja{user_id}",
        email_enc="encrypted",
        email_hash=str(user_id).zfill(64),
        username_asli_enc="encrypted",
        password_hash="hashed",
        role=role,
        status=UserStatus.active,
    )


def make_post(post_id=42, user_id=2):
    return Post(
        id=post_id,
        user_id=user_id,
        content="reported post",
        deleted_at=None,
        deleted_by=None,
    )


def make_report(
    status=ReportStatus.pending, target_post_id=42, target_user_id=None
):
    return Report(
        id=9,
        reporter_id=1,
        target_post_id=target_post_id,
        target_user_id=target_user_id,
        kategori=ReportCategory.spam,
        alasan=None,
        status=status,
        tindakan=ModerationAction.none,
        catatan_moderator=None,
        handled_by=None,
        handled_at=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


class ReportSession:
    def __init__(self, scalar_results=None):
        self.scalar_results = list(scalar_results or [])
        self.added = []
        self.commits = 0

    async def scalar(self, statement):
        return self.scalar_results.pop(0)

    def add(self, value):
        self.added.append(value)

    async def commit(self):
        self.commits += 1

    async def refresh(self, value):
        if isinstance(value, Report):
            value.id = 9
            value.created_at = value.created_at or datetime.now(timezone.utc)
            value.updated_at = value.updated_at or datetime.now(timezone.utc)


def test_report_schema_requires_exactly_one_target():
    with pytest.raises(ValidationError):
        ReportCreate(kategori=ReportCategory.spam)
    with pytest.raises(ValidationError):
        ReportCreate(
            target_post_id=42,
            target_user_anon_id="kabut_senja2",
            kategori=ReportCategory.spam,
        )


@pytest.mark.asyncio
async def test_report_creation_validates_target_and_rejects_duplicate_open_report():
    reporter = make_user()
    post = make_post()
    session = ReportSession([reporter, post, None])
    data = ReportCreate(target_post_id=post.id, kategori=ReportCategory.spam)

    result = await report_service.create_report(session, reporter, data)

    assert result.target_post_id == post.id
    assert result.target_user_anon_id is None
    assert result.status == ReportStatus.pending
    assert session.commits == 1

    duplicate = ReportSession([reporter, post, 5])
    with pytest.raises(ConflictError) as exc:
        await report_service.create_report(duplicate, reporter, data)
    assert exc.value.code == "DUPLICATE_OPEN_REPORT"
    assert duplicate.commits == 0


@pytest.mark.asyncio
async def test_report_endpoint_accepts_valid_post_report():
    reporter = make_user()
    post = make_post()
    session = ReportSession([reporter, post, None])

    async def override_db():
        yield session

    async def override_user():
        return reporter

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/reports",
                json={"target_post_id": post.id, "kategori": "spam"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["target_post_id"] == post.id
    assert response.json()["status"] == ReportStatus.pending.value
    assert session.commits == 1


@pytest.mark.asyncio
async def test_reporter_cannot_report_own_post():
    reporter = make_user()
    session = ReportSession([reporter, make_post(user_id=reporter.id)])
    data = ReportCreate(target_post_id=42, kategori=ReportCategory.spam)

    with pytest.raises(ConflictError) as exc:
        await report_service.create_report(session, reporter, data)

    assert exc.value.code == "SELF_REPORT"
    assert session.commits == 0


@pytest.mark.asyncio
async def test_moderation_requires_review_then_applies_post_deletion():
    moderator = make_user(8, UserRole.moderator)
    report = make_report()
    post = make_post()
    session = ReportSession([report, report, post])

    reviewing = await report_service.moderate_report(
        session,
        moderator,
        report.id,
        ReportModerationIn(status=ReportStatus.reviewing),
    )
    assert reviewing.status == ReportStatus.reviewing
    assert report.handled_by == moderator.id
    assert report.handled_at is None

    result = await report_service.moderate_report(
        session,
        moderator,
        report.id,
        ReportModerationIn(
            status=ReportStatus.actioned,
            tindakan=ModerationAction.delete_post,
        ),
    )

    assert result.status == ReportStatus.actioned
    assert report.handled_by == moderator.id
    assert report.handled_at is not None
    assert post.deleted_at is not None
    assert post.deleted_by == moderator.id
    notifications = [
        item for item in session.added if isinstance(item, Notification)
    ]
    assert len(notifications) == 1
    assert notifications[0].type == NotificationType.report_result
    assert notifications[0].recipient_id == report.reporter_id
    assert session.commits == 2


@pytest.mark.asyncio
async def test_moderation_can_suspend_reported_account():
    moderator = make_user(8, UserRole.moderator)
    target_user = make_user(2)
    report = make_report(
        status=ReportStatus.reviewing,
        target_post_id=None,
        target_user_id=target_user.id,
    )
    session = ReportSession([report, target_user])

    result = await report_service.moderate_report(
        session,
        moderator,
        report.id,
        ReportModerationIn(
            status=ReportStatus.actioned,
            tindakan=ModerationAction.suspend_account,
        ),
    )

    assert result.status == ReportStatus.actioned
    assert target_user.status == UserStatus.suspended
    assert report.handled_by == moderator.id
    assert report.handled_at is not None
    assert session.commits == 1


@pytest.mark.asyncio
async def test_moderation_rejects_invalid_transition():
    moderator = make_user(8, UserRole.admin)
    report = make_report()
    session = ReportSession([report])

    with pytest.raises(ConflictError) as exc:
        await report_service.moderate_report(
            session,
            moderator,
            report.id,
            ReportModerationIn(
                status=ReportStatus.actioned,
                tindakan=ModerationAction.delete_post,
            ),
        )

    assert exc.value.code == "INVALID_REPORT_TRANSITION"
    assert session.commits == 0


@pytest.mark.asyncio
async def test_admin_routes_reject_regular_users():
    user = make_user()
    session = ReportSession()

    async def override_db():
        yield session

    async def override_user():
        return user

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/admin/reports")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
