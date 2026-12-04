from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hashtag import Hashtag
from app.models.post import Post
from app.models.post_hashtag import PostHashtag
from app.models.user import User, UserStatus
from app.schemas.post import PostOut
from app.schemas.social import (
    SearchOut,
    TrendingItemOut,
    TrendingOut,
)


async def trending(
    db: AsyncSession, limit: int, offset: int
) -> TrendingOut:
    usage_count = func.count(PostHashtag.post_id)
    last_used_at = func.max(PostHashtag.created_at)
    statement = (
        select(Hashtag.tag, usage_count, last_used_at)
        .join(PostHashtag, PostHashtag.hashtag_id == Hashtag.id)
        .join(Post, Post.id == PostHashtag.post_id)
        .join(User, User.id == Post.user_id)
        .where(
            PostHashtag.created_at >= func.now() - text("INTERVAL '24 hours'"),
            Post.deleted_at.is_(None),
            User.status == UserStatus.active,
        )
        .group_by(Hashtag.id, Hashtag.tag)
        .order_by(
            usage_count.desc(),
            last_used_at.desc(),
            Hashtag.tag.asc(),
        )
        .offset(offset)
        .limit(limit + 1)
    )
    result = await db.execute(statement)
    rows = result.all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    return TrendingOut(
        items=[
            TrendingItemOut(
                tag=tag.lower(),
                usage_count=count,
                last_used_at=last_used,
            )
            for tag, count, last_used in page_rows
        ],
        limit=limit,
        offset=offset,
        has_more=has_more,
        next_offset=offset + len(page_rows) if has_more else None,
    )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def search(
    db: AsyncSession, query: str, limit: int, offset: int
) -> SearchOut:
    query = query.strip()
    if query.startswith("#"):
        tag = query[1:].strip().lower()
        statement = (
            select(Post, User.anon_id)
            .join(PostHashtag, PostHashtag.post_id == Post.id)
            .join(Hashtag, Hashtag.id == PostHashtag.hashtag_id)
            .join(User, User.id == Post.user_id)
            .where(
                Hashtag.tag == tag,
                Post.deleted_at.is_(None),
                User.status == UserStatus.active,
            )
        )
    elif query:
        pattern = f"%{_escape_like(query)}%"
        statement = (
            select(Post, User.anon_id)
            .join(User, User.id == Post.user_id)
            .where(
                Post.deleted_at.is_(None),
                User.status == UserStatus.active,
                or_(
                    Post.content.ilike(pattern, escape="\\"),
                    User.anon_id.ilike(pattern, escape="\\"),
                ),
            )
        )
    else:
        return SearchOut(
            items=[],
            limit=limit,
            offset=offset,
            has_more=False,
            next_offset=None,
        )

    statement = (
        statement.order_by(Post.created_at.desc(), Post.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    result = await db.execute(statement)
    rows = result.all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    return SearchOut(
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
