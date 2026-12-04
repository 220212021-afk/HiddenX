from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.post import Post
from app.models.user import User
from app.schemas.post import PostCreate, PostOut


async def create_post(db: AsyncSession, user: User, data: PostCreate) -> PostOut:
    if data.parent_id is not None:
        parent = await db.scalar(
            select(Post.id).where(
                Post.id == data.parent_id,
                Post.deleted_at.is_(None),
            )
        )
        if parent is None:
            raise NotFoundError("Post parent tidak ditemukan", code="POST_NOT_FOUND")

    if data.repost_of_id is not None:
        original = await db.scalar(
            select(Post.id).where(
                Post.id == data.repost_of_id,
                Post.deleted_at.is_(None),
            )
        )
        if original is None:
            raise NotFoundError("Post tidak ditemukan", code="POST_NOT_FOUND")

    post = Post(
        user_id=user.id,
        content=data.content,
        image_url=str(data.image_url) if data.image_url is not None else None,
        parent_id=data.parent_id,
        repost_of_id=data.repost_of_id,
    )
    db.add(post)
    await db.commit()
    await db.refresh(post)

    return PostOut(
        id=post.id,
        anon_id=user.anon_id,
        content=post.content,
        image_url=post.image_url,
        parent_id=post.parent_id,
        repost_of_id=post.repost_of_id,
        created_at=post.created_at,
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
