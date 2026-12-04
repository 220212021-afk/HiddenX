from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Hashtag(Base):
    __tablename__ = "hashtags"
    __table_args__ = (
        CheckConstraint(
            "tag = lower(tag) AND char_length(btrim(tag)) > 0 AND tag !~ '\\s'",
            name="chk_hashtags_normalized",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tag: Mapped[str] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
