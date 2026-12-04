from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginIn, RefreshTokenIn, RegisterIn, TokenOut
from app.schemas.user import UserPublic
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

depends_db = Depends(get_db)


@router.post(
    "/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED
)
async def register(data: RegisterIn, db: AsyncSession = depends_db):
    return await auth_service.register(db, data)


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, db: AsyncSession = depends_db):
    access_token, refresh_token, _ = await auth_service.login(db, data)
    return TokenOut(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    data: RefreshTokenIn,
    db: AsyncSession = depends_db,
    user: User = Depends(get_current_user),
) -> None:
    await auth_service.logout(db, user.id, data.refresh_token)


@router.post("/refresh", response_model=TokenOut)
async def refresh(data: RefreshTokenIn, db: AsyncSession = depends_db):
    access_token, refresh_token, _ = await auth_service.refresh(
        db, data.refresh_token
    )
    return TokenOut(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )
