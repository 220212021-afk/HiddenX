from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator


class PostCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    content: str | None = Field(default=None, max_length=280)
    image_url: AnyHttpUrl | None = None
    parent_id: int | None = Field(default=None, gt=0)
    repost_of_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_post_type(self):
        if self.parent_id is not None and self.repost_of_id is not None:
            raise ValueError("a post cannot be both a reply and a repost")
        if self.content is not None and not self.content:
            raise ValueError("content cannot be empty")
        if self.repost_of_id is None and self.content is None:
            raise ValueError("content is required unless this is a repost")
        if (
            self.repost_of_id is not None
            and self.content is None
            and self.image_url is not None
        ):
            raise ValueError("a pure repost cannot include an image")
        return self


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    anon_id: str
    content: str | None
    image_url: str | None
    parent_id: int | None = None
    repost_of_id: int | None = None
    created_at: datetime


class ReplyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    content: str = Field(min_length=1, max_length=280)
    image_url: AnyHttpUrl | None = None


class RepostCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    content: str | None = Field(default=None, max_length=280)
    image_url: AnyHttpUrl | None = None

    @model_validator(mode="after")
    def validate_repost(self):
        if self.content is not None and not self.content:
            raise ValueError("content cannot be empty")
        if self.content is None and self.image_url is not None:
            raise ValueError("a pure repost cannot include an image")
        return self


class ThreadContextOut(BaseModel):
    root_post_id: int
    root_anon_id: str
    root_content: str | None
    depth: int


class ReplyOut(PostOut):
    thread_context: ThreadContextOut


class FeedOut(BaseModel):
    items: list[PostOut]
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None
