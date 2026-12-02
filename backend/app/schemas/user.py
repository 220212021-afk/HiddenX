from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.user import UserRole, UserStatus


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    anon_id: str
    bio: str | None = None
    avatar_url: str | None = None
    role: UserRole
    status: UserStatus
    created_at: datetime
