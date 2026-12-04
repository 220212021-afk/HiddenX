from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.notification import Notification
from app.models.user import User
from app.schemas.social import (
    NotificationOut,
    NotificationPageOut,
    NotificationReadIn,
)


async def list_notifications(
    db: AsyncSession,
    user: User,
    unread_only: bool,
    limit: int,
    offset: int,
) -> NotificationPageOut:
    statement = select(Notification).where(Notification.recipient_id == user.id)
    if unread_only:
        statement = statement.where(Notification.is_read.is_(False))
    statement = (
        statement.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    result = await db.execute(statement)
    rows = result.scalars().all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    return NotificationPageOut(
        items=[NotificationOut.model_validate(notification) for notification in page_rows],
        limit=limit,
        offset=offset,
        has_more=has_more,
        next_offset=offset + len(page_rows) if has_more else None,
    )


async def mark_notification(
    db: AsyncSession,
    user: User,
    notification_id: int,
    data: NotificationReadIn,
) -> NotificationOut:
    notification = await db.scalar(
        select(Notification)
        .where(
            Notification.id == notification_id,
            Notification.recipient_id == user.id,
        )
        .with_for_update()
    )
    if notification is None:
        raise NotFoundError(
            "Notifikasi tidak ditemukan", code="NOTIFICATION_NOT_FOUND"
        )

    if notification.is_read != data.is_read:
        notification.is_read = data.is_read
        notification.read_at = datetime.now(timezone.utc) if data.is_read else None
        await db.commit()
        await db.refresh(notification)
    return NotificationOut.model_validate(notification)
