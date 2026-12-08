from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.follow import Follow
from app.models.like import Like
from app.models.notification import Notification, NotificationType
from app.models.post import Post
from app.models.user import User, UserStatus
from app.schemas.post import FeedOut, PostOut
from app.schemas.social import FollowStateOut, LikeStateOut


async def following_feed(
    db: AsyncSession, user: User, limit: int, offset: int
) -> FeedOut:
    statement = (
        select(Post, User.anon_id)
        .join(User, User.id == Post.user_id)
        .where(
            or_(
                Post.user_id == user.id,
                Post.user_id.in_(
                    select(Follow.followed_id).where(Follow.follower_id == user.id)
                ),
            ),
            Post.deleted_at.is_(None),
            User.status == UserStatus.active,
        )
        .order_by(Post.created_at.desc(), Post.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    result = await db.execute(statement)
    rows = result.all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    return FeedOut(
        items=[
            PostOut(
                id=post.id,
                anon_id=anon_id,
                content=post.content,
                image_url=post.image_url,
                parent_id=post.parent_id,
                repost_of_id=post.repost_of_id,
                created_at=post.created_at,
            )
            for post, anon_id in page_rows
        ],
        limit=limit,
        offset=offset,
        has_more=has_more,
        next_offset=offset + len(page_rows) if has_more else None,
    )


async def toggle_follow(
    db: AsyncSession, user: User, anon_id: str
) -> FollowStateOut:
    follower = await db.scalar(
        select(User).where(User.id == user.id).with_for_update()
    )
    if follower is None:
        raise NotFoundError("Pengguna tidak ditemukan", code="USER_NOT_FOUND")

    followed = await db.scalar(
        select(User).where(
            User.anon_id == anon_id,
            User.status == UserStatus.active,
        )
    )
    if followed is None:
        raise NotFoundError("Pengguna tidak ditemukan", code="USER_NOT_FOUND")
    if follower.id == followed.id:
        raise ConflictError("Tidak dapat mengikuti diri sendiri", code="SELF_FOLLOW")

    existing = await db.scalar(
        select(Follow).where(
            Follow.follower_id == follower.id,
            Follow.followed_id == followed.id,
        )
    )
    if existing is not None:
        await db.delete(existing)
        following = False
    else:
        db.add(Follow(follower_id=follower.id, followed_id=followed.id))
        db.add(
            Notification(
                recipient_id=followed.id,
                actor_id=follower.id,
                type=NotificationType.follow,
            )
        )
        following = True

    await db.commit()
    return FollowStateOut(following=following)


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
