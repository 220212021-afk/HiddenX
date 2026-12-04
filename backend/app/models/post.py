from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin


class Post(TimestampMixin, Base):
    __tablename__ = "posts"
    __table_args__ = (
        CheckConstraint(
            "content IS NULL OR char_length(content) <= 280",
            name="chk_posts_content_length",
        ),
        CheckConstraint(
            "(repost_of_id IS NOT NULL AND parent_id IS NULL) "
            "OR (content IS NOT NULL AND char_length(btrim(content)) > 0)",
            name="chk_posts_content_required_unless_pure_repost",
        ),
        CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="chk_posts_no_self_parent",
        ),
        CheckConstraint(
            "repost_of_id IS NULL OR repost_of_id <> id",
            name="chk_posts_no_self_repost",
        ),
        Index(
            "uq_posts_pure_repost_active",
            "user_id",
            "repost_of_id",
            unique=True,
            postgresql_where=text(
                "repost_of_id IS NOT NULL AND content IS NULL "
                "AND deleted_at IS NULL"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    content: Mapped[str | None] = mapped_column(String(280))
    image_url: Mapped[str | None] = mapped_column(Text)
    parent_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("posts.id", ondelete="CASCADE")
    )
    repost_of_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("posts.id", ondelete="CASCADE")
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
