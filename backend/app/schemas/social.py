from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.notification import NotificationType
from app.models.report import ModerationAction, ReportCategory, ReportStatus


class SchemaBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RefreshTokenOut(SchemaBase):
    id: int
    expires_at: datetime
    revoked_at: datetime | None = None
    created_at: datetime


class FollowOut(SchemaBase):
    follower_id: int
    followed_id: int
    created_at: datetime


class FollowStateOut(BaseModel):
    following: bool


class LikeOut(SchemaBase):
    user_id: int
    post_id: int
    created_at: datetime


class LikeStateOut(BaseModel):
    liked: bool
    like_count: int


class HashtagOut(SchemaBase):
    id: int
    tag: str
    created_at: datetime


class ReportCreate(SchemaBase):
    target_post_id: int | None = None
    target_user_id: int | None = None
    kategori: ReportCategory
    alasan: str | None = Field(default=None, max_length=5000)


class ReportOut(SchemaBase):
    id: int
    reporter_id: int
    target_post_id: int | None = None
    target_user_id: int | None = None
    kategori: ReportCategory
    alasan: str | None = None
    status: ReportStatus
    tindakan: ModerationAction
    catatan_moderator: str | None = None
    handled_by: int | None = None
    handled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class NotificationOut(SchemaBase):
    id: int
    recipient_id: int
    actor_id: int | None = None
    type: NotificationType
    post_id: int | None = None
    report_id: int | None = None
    message: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime
