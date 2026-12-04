from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.notification import Notification, NotificationType
from app.models.post import Post
from app.models.report import (
    ModerationAction,
    Report,
    ReportStatus,
)
from app.models.user import User, UserStatus
from app.schemas.social import (
    ReportCreate,
    ReportModerationIn,
    ReportOut,
    ReportPageOut,
    ReportSubmittedOut,
)

_OPEN_STATUSES = (ReportStatus.pending, ReportStatus.reviewing)


async def create_report(
    db: AsyncSession, reporter: User, data: ReportCreate
) -> ReportSubmittedOut:
    reporter = await db.scalar(
        select(User).where(User.id == reporter.id).with_for_update()
    )
    if reporter is None:
        raise NotFoundError("Pelapor tidak ditemukan", code="USER_NOT_FOUND")

    target_user_id = None
    if data.target_post_id is not None:
        target_post = await db.scalar(
            select(Post)
            .where(
                Post.id == data.target_post_id,
                Post.deleted_at.is_(None),
            )
        )
        if target_post is None:
            raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")
        if target_post.user_id == reporter.id:
            raise ConflictError("Tidak dapat melaporkan post sendiri", code="SELF_REPORT")
    else:
        target_user = await db.scalar(
            select(User)
            .where(
                User.anon_id == data.target_user_anon_id,
                User.status == UserStatus.active,
            )
        )
        if target_user is None:
            raise NotFoundError("Pengguna tidak ditemukan", code="USER_NOT_FOUND")
        if target_user.id == reporter.id:
            raise ConflictError("Tidak dapat melaporkan diri sendiri", code="SELF_REPORT")
        target_user_id = target_user.id

    duplicate_query = select(Report.id).where(
        Report.reporter_id == reporter.id,
        Report.status.in_(_OPEN_STATUSES),
    )
    if data.target_post_id is not None:
        duplicate_query = duplicate_query.where(
            Report.target_post_id == data.target_post_id,
            Report.target_user_id.is_(None),
        )
    else:
        duplicate_query = duplicate_query.where(
            Report.target_user_id == target_user_id,
            Report.target_post_id.is_(None),
        )
    if await db.scalar(duplicate_query) is not None:
        raise ConflictError(
            "Laporan untuk target ini masih terbuka",
            code="DUPLICATE_OPEN_REPORT",
        )

    report = Report(
        reporter_id=reporter.id,
        target_post_id=data.target_post_id,
        target_user_id=target_user_id,
        kategori=data.kategori,
        alasan=data.alasan,
        status=ReportStatus.pending,
        tindakan=ModerationAction.none,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return ReportSubmittedOut(
        id=report.id,
        target_post_id=report.target_post_id,
        target_user_anon_id=data.target_user_anon_id,
        kategori=report.kategori,
        alasan=report.alasan,
        status=report.status,
        created_at=report.created_at,
    )


async def list_reports(
    db: AsyncSession,
    status: ReportStatus | None,
    limit: int,
    offset: int,
) -> ReportPageOut:
    statement = select(Report)
    if status is None:
        statement = statement.where(Report.status.in_(_OPEN_STATUSES))
    else:
        statement = statement.where(Report.status == status)
    statement = (
        statement.order_by(Report.created_at.asc(), Report.id.asc())
        .offset(offset)
        .limit(limit + 1)
    )
    result = await db.execute(statement)
    rows = result.scalars().all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return ReportPageOut(
        items=[ReportOut.model_validate(report) for report in page_rows],
        limit=limit,
        offset=offset,
        has_more=has_more,
        next_offset=offset + len(page_rows) if has_more else None,
    )


async def moderate_report(
    db: AsyncSession,
    moderator: User,
    report_id: int,
    data: ReportModerationIn,
) -> ReportOut:
    report = await db.scalar(
        select(Report).where(Report.id == report_id).with_for_update()
    )
    if report is None:
        raise NotFoundError("Laporan tidak ditemukan", code="REPORT_NOT_FOUND")

    if report.status == ReportStatus.pending:
        if (
            data.status != ReportStatus.reviewing
            or data.tindakan != ModerationAction.none
        ):
            raise ConflictError(
                "Laporan harus masuk tahap peninjauan terlebih dahulu",
                code="INVALID_REPORT_TRANSITION",
            )
        report.status = ReportStatus.reviewing
        report.handled_by = moderator.id
        report.catatan_moderator = data.catatan_moderator
        await db.commit()
        await db.refresh(report)
        return ReportOut.model_validate(report)

    if report.status != ReportStatus.reviewing:
        raise ConflictError(
            "Laporan sudah selesai diproses",
            code="INVALID_REPORT_TRANSITION",
        )
    if data.status not in (ReportStatus.actioned, ReportStatus.rejected):
        raise ConflictError(
            "Laporan hanya dapat ditindaklanjuti atau ditolak",
            code="INVALID_REPORT_TRANSITION",
        )
    if data.status == ReportStatus.rejected:
        if data.tindakan != ModerationAction.none:
            raise ConflictError(
                "Laporan yang ditolak tidak boleh memiliki tindakan",
                code="INVALID_REPORT_ACTION",
            )
    elif data.tindakan == ModerationAction.none:
        raise ConflictError(
            "Laporan yang ditindaklanjuti memerlukan tindakan",
            code="INVALID_REPORT_ACTION",
        )

    await _apply_action(db, report, data.tindakan, moderator.id)
    report.status = data.status
    report.tindakan = data.tindakan
    report.catatan_moderator = data.catatan_moderator
    report.handled_by = moderator.id
    report.handled_at = datetime.now(timezone.utc)
    db.add(
        Notification(
            recipient_id=report.reporter_id,
            actor_id=moderator.id,
            type=NotificationType.report_result,
            report_id=report.id,
        )
    )
    await db.commit()
    await db.refresh(report)
    return ReportOut.model_validate(report)


async def _apply_action(
    db: AsyncSession,
    report: Report,
    action: ModerationAction,
    moderator_id: int,
) -> None:
    post = None
    needs_post = report.target_post_id is not None and action in (
        ModerationAction.delete_post,
        ModerationAction.delete_post_and_suspend,
        ModerationAction.suspend_account,
    )
    if needs_post:
        post = await db.scalar(
            select(Post)
            .where(Post.id == report.target_post_id)
            .with_for_update()
        )
        if post is None:
            raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")

    if action in (
        ModerationAction.delete_post,
        ModerationAction.delete_post_and_suspend,
    ):
        if report.target_post_id is None:
            raise ConflictError(
                "Tindakan ini memerlukan laporan post",
                code="INVALID_REPORT_ACTION",
            )
        if post is None:
            raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")

    if action in (
        ModerationAction.delete_post,
        ModerationAction.delete_post_and_suspend,
    ):
        if post.deleted_at is None:
            post.deleted_at = datetime.now(timezone.utc)
            post.deleted_by = moderator_id

    if action in (
        ModerationAction.suspend_account,
        ModerationAction.delete_post_and_suspend,
    ):
        if report.target_user_id is not None:
            target_user_id = report.target_user_id
        elif post is not None:
            target_user_id = post.user_id
        else:
            raise ConflictError(
                "Tindakan ini memerlukan target akun",
                code="INVALID_REPORT_ACTION",
            )

        target_user = await db.scalar(
            select(User).where(User.id == target_user_id).with_for_update()
        )
        if target_user is None:
            raise NotFoundError("Pengguna tidak ditemukan", code="USER_NOT_FOUND")
        target_user.status = UserStatus.suspended
