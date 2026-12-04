from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.social import FollowStateOut
from app.schemas.user import UserPublic
from app.services import social_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserPublic)
async def read_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/{anon_id}/follow", response_model=FollowStateOut)
async def toggle_follow(
    anon_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await social_service.toggle_follow(db, current_user, anon_id)
