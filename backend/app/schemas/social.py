from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.notification import NotificationType
from app.models.report import ModerationAction, ReportCategory, ReportStatus
from app.schemas.post import PostOut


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
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    target_post_id: int | None = Field(default=None, gt=0)
    target_user_anon_id: str | None = Field(default=None, min_length=1, max_length=50)
    kategori: ReportCategory
    alasan: str | None = Field(default=None, max_length=5000)

    @field_validator("target_user_anon_id")
    @classmethod
    def normalize_target_anon_id(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @model_validator(mode="after")
    def validate_single_target(self):
        if (self.target_post_id is None) == (self.target_user_anon_id is None):
            raise ValueError("provide exactly one report target")
        if self.target_user_anon_id == "":
            raise ValueError("target_user_anon_id cannot be empty")
        return self


class ReportSubmittedOut(BaseModel):
    id: int
    target_post_id: int | None
    target_user_anon_id: str | None
    kategori: ReportCategory
    alasan: str | None
    status: ReportStatus
    created_at: datetime


class ReportModerationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ReportStatus
    tindakan: ModerationAction = ModerationAction.none
    catatan_moderator: str | None = Field(default=None, max_length=5000)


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


class NotificationReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_read: bool


class NotificationPageOut(BaseModel):
    items: list[NotificationOut]
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None


class ReportPageOut(BaseModel):
    items: list[ReportOut]
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None


class TrendingItemOut(BaseModel):
    tag: str
    usage_count: int
    last_used_at: datetime


class TrendingOut(BaseModel):
    items: list[TrendingItemOut]
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None


class SearchOut(BaseModel):
    items: list[PostOut]
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None
