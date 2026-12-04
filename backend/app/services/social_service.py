from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.like import Like
from app.models.notification import Notification, NotificationType
from app.models.post import Post
from app.models.user import User
from app.schemas.social import LikeStateOut


async def like_post(db: AsyncSession, user: User, post_id: int) -> LikeStateOut:
    post = await db.scalar(
        select(Post).where(Post.id == post_id, Post.deleted_at.is_(None))
    )
    if post is None:
        raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")

    inserted_user_id = await db.scalar(
        insert(Like)
        .values(user_id=user.id, post_id=post.id)
        .on_conflict_do_nothing(index_elements=[Like.user_id, Like.post_id])
        .returning(Like.user_id)
    )
    if inserted_user_id is not None and post.user_id != user.id:
        db.add(
            Notification(
                recipient_id=post.user_id,
                actor_id=user.id,
                type=NotificationType.like,
                post_id=post.id,
            )
        )

    like_count = await db.scalar(
        select(func.count()).select_from(Like).where(Like.post_id == post.id)
    )
    await db.commit()
    return LikeStateOut(liked=True, like_count=like_count or 0)


async def unlike_post(db: AsyncSession, user: User, post_id: int) -> LikeStateOut:
    post = await db.scalar(
        select(Post).where(Post.id == post_id, Post.deleted_at.is_(None))
    )
    if post is None:
        raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")

    await db.execute(
        delete(Like).where(Like.user_id == user.id, Like.post_id == post.id)
    )
    like_count = await db.scalar(
        select(func.count()).select_from(Like).where(Like.post_id == post.id)
    )
    await db.commit()
    return LikeStateOut(liked=False, like_count=like_count or 0)
