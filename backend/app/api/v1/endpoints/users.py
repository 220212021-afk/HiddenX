from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.social import FollowStateOut
from app.schemas.user import PublicProfileOut, UserPublic
from app.services import profile_service, social_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserPublic)
async def read_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/{anon_id}", response_model=PublicProfileOut)
async def read_public_profile(
    anon_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    return await profile_service.get_public_profile(db, anon_id, limit, offset)


@router.post("/{anon_id}/follow", response_model=FollowStateOut)
async def toggle_follow(
    anon_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await social_service.toggle_follow(db, current_user, anon_id)
