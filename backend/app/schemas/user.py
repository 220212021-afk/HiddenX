from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.user import UserRole, UserStatus
from app.schemas.post import PostOut


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    anon_id: str
    bio: str | None = None
    avatar_url: str | None = None
    role: UserRole
    status: UserStatus
    created_at: datetime


class PublicProfileOut(BaseModel):
    anon_id: str
    bio: str | None
    avatar_url: str | None
    followers_count: int
    following_count: int
    posts_count: int
    posts: list[PostOut]
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None
