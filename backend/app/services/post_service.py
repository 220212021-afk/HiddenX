from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.notification import Notification, NotificationType
from app.models.post import Post
from app.models.user import User
from app.schemas.post import (
    PostCreate,
    PostOut,
    ReplyCreate,
    ReplyOut,
    RepostCreate,
    ThreadContextOut,
)


def _post_out(post: Post, user: User) -> PostOut:
    return PostOut(
        id=post.id,
        anon_id=user.anon_id,
        content=post.content,
        image_url=post.image_url,
        parent_id=post.parent_id,
        repost_of_id=post.repost_of_id,
        created_at=post.created_at,
    )


async def create_post(db: AsyncSession, user: User, data: PostCreate) -> PostOut:
    original = None
    if data.parent_id is not None:
        parent = await db.scalar(
            select(Post)
            .where(
                Post.id == data.parent_id,
                Post.deleted_at.is_(None),
            )
            .with_for_update()
        )
        if parent is None:
            raise NotFoundError("Post parent tidak ditemukan", code="POST_NOT_FOUND")
        if parent.parent_id is not None:
            raise ConflictError(
                "Balasan hanya dapat dibuat pada post utama",
                code="REPLY_DEPTH_EXCEEDED",
            )

    if data.repost_of_id is not None:
        original = await db.scalar(
            select(Post)
            .where(
                Post.id == data.repost_of_id,
                Post.deleted_at.is_(None),
            )
            .with_for_update()
        )
        if original is None:
            raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")
        if data.content is None:
            existing_repost = await db.scalar(
                select(Post.id).where(
                    Post.user_id == user.id,
                    Post.repost_of_id == original.id,
                    Post.content.is_(None),
                    Post.deleted_at.is_(None),
                )
            )
            if existing_repost is not None:
                raise ConflictError(
                    "Post sudah di-repost", code="DUPLICATE_REPOST"
                )

    post = Post(
        user_id=user.id,
        content=data.content,
        image_url=str(data.image_url) if data.image_url is not None else None,
        parent_id=data.parent_id,
        repost_of_id=data.repost_of_id,
    )
    db.add(post)
    if original is not None and original.user_id != user.id:
        db.add(
            Notification(
                recipient_id=original.user_id,
                actor_id=user.id,
                type=NotificationType.repost,
                post_id=original.id,
            )
        )
    await db.commit()
    await db.refresh(post)

    return _post_out(post, user)


async def reply_to_post(
    db: AsyncSession, user: User, post_id: int, data: ReplyCreate
) -> ReplyOut:
    parent = await db.scalar(
        select(Post)
        .where(Post.id == post_id, Post.deleted_at.is_(None))
        .with_for_update()
    )
    if parent is None:
        raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")
    if parent.parent_id is not None:
        raise ConflictError(
            "Balasan hanya dapat dibuat pada post utama",
            code="REPLY_DEPTH_EXCEEDED",
        )

    root_author = await db.get(User, parent.user_id)
    if root_author is None:
        raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")

    post = Post(
        user_id=user.id,
        content=data.content,
        image_url=str(data.image_url) if data.image_url is not None else None,
        parent_id=parent.id,
    )
    db.add(post)
    if root_author.id != user.id:
        db.add(
            Notification(
                recipient_id=root_author.id,
                actor_id=user.id,
                type=NotificationType.reply,
                post_id=parent.id,
            )
        )
    await db.commit()
    await db.refresh(post)

    return ReplyOut(
        **_post_out(post, user).model_dump(),
        thread_context=ThreadContextOut(
            root_post_id=parent.id,
            root_anon_id=root_author.anon_id,
            root_content=parent.content,
            depth=1,
        ),
    )


async def repost_post(
    db: AsyncSession, user: User, post_id: int, data: RepostCreate
) -> PostOut:
    return await create_post(
        db,
        user,
        PostCreate(
            content=data.content,
            image_url=data.image_url,
            repost_of_id=post_id,
        ),
    )


async def delete_post(db: AsyncSession, user: User, post_id: int) -> None:
    post = await db.scalar(
        select(Post).where(Post.id == post_id).with_for_update()
    )
    if post is None:
        raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")
    if post.user_id != user.id:
        raise ForbiddenError(
            "Tidak dapat menghapus post pengguna lain", code="POST_FORBIDDEN"
        )
    if post.deleted_at is not None:
        return

    post.deleted_at = datetime.now(timezone.utc)
    post.deleted_by = user.id
    await db.commit()
