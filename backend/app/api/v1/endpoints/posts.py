from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.post import (
    FeedOut,
    PostCreate,
    PostOut,
    ReplyCreate,
    ReplyOut,
    RepostCreate,
)
from app.schemas.social import LikeStateOut
from app.services import post_service, social_service

router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("/feed", response_model=FeedOut)
async def following_feed(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await social_service.following_feed(db, current_user, limit, offset)


@router.post("", response_model=PostOut, status_code=status.HTTP_201_CREATED)
async def create_post(
    data: PostCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await post_service.create_post(db, current_user, data)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    await post_service.delete_post(db, current_user, post_id)


@router.post(
    "/{post_id}/reply",
    response_model=ReplyOut,
    status_code=status.HTTP_201_CREATED,
)
async def reply_to_post(
    post_id: int,
    data: ReplyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await post_service.reply_to_post(db, current_user, post_id, data)


@router.post(
    "/{post_id}/repost",
    response_model=PostOut,
    status_code=status.HTTP_201_CREATED,
)
async def repost_post(
    post_id: int,
    data: RepostCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await post_service.repost_post(db, current_user, post_id, data)


@router.post("/{post_id}/like", response_model=LikeStateOut)
async def like_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await social_service.like_post(db, current_user, post_id)


@router.delete("/{post_id}/like", response_model=LikeStateOut)
async def unlike_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await social_service.unlike_post(db, current_user, post_id)
