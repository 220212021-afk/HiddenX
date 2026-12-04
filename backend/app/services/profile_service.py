from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.follow import Follow
from app.models.post import Post
from app.models.user import User, UserStatus
from app.schemas.post import PostOut
from app.schemas.user import PublicProfileOut


async def get_public_profile(
    db: AsyncSession, anon_id: str, limit: int, offset: int
) -> PublicProfileOut:
    followers_count = (
        select(func.count())
        .select_from(Follow)
        .where(Follow.followed_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    following_count = (
        select(func.count())
        .select_from(Follow)
        .where(Follow.follower_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    posts_count = (
        select(func.count())
        .select_from(Post)
        .where(Post.user_id == User.id, Post.deleted_at.is_(None))
        .correlate(User)
        .scalar_subquery()
    )

    profile_result = await db.execute(
        select(
            User.id,
            User.anon_id,
            User.bio,
            User.avatar_url,
            followers_count.label("followers_count"),
            following_count.label("following_count"),
            posts_count.label("posts_count"),
        ).where(
            User.anon_id == anon_id,
            User.status == UserStatus.active,
        )
    )
    profile = profile_result.one_or_none()
    if profile is None:
        raise NotFoundError("Profil tidak ditemukan", code="PROFILE_NOT_FOUND")

    user_id, anon_id, bio, avatar_url, followers, following, post_count = profile
    posts_result = await db.execute(
        select(Post)
        .where(
            Post.user_id == user_id,
            Post.deleted_at.is_(None),
        )
        .order_by(Post.created_at.desc(), Post.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    rows = posts_result.scalars().all()
    has_more = len(rows) > limit
    page_posts = rows[:limit]

    return PublicProfileOut(
        anon_id=anon_id,
        bio=bio,
        avatar_url=avatar_url,
        followers_count=followers,
        following_count=following,
        posts_count=post_count,
        posts=[
            PostOut(
                id=post.id,
                anon_id=anon_id,
                content=post.content,
                image_url=post.image_url,
                parent_id=post.parent_id,
                repost_of_id=post.repost_of_id,
                created_at=post.created_at,
            )
            for post in page_posts
        ],
        limit=limit,
        offset=offset,
        has_more=has_more,
        next_offset=offset + len(page_posts) if has_more else None,
    )
