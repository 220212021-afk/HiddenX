from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PostCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    content: str = Field(min_length=1, max_length=280)
    image_url: str | None = None


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    anon_id: str
    content: str | None
    image_url: str | None
    parent_id: int | None = None
    repost_of_id: int | None = None
    created_at: datetime
