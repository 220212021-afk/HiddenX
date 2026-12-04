import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin


class ReportCategory(str, enum.Enum):
    spam = "spam"
    hate_speech = "ujaran_kebencian"
    harassment = "pelecehan"
    illegal_content = "konten_ilegal"
    other = "lainnya"


class ReportStatus(str, enum.Enum):
    pending = "menunggu_tinjauan"
    reviewing = "sedang_ditinjau"
    actioned = "ditindaklanjuti"
    rejected = "ditolak"


class ModerationAction(str, enum.Enum):
    none = "tidak_ada"
    delete_post = "hapus_post"
    suspend_account = "suspend_akun"
    delete_post_and_suspend = "hapus_post_dan_suspend"


class Report(TimestampMixin, Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "target_post_id IS NOT NULL OR target_user_id IS NOT NULL",
            name="chk_reports_has_target",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    reporter_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE")
    )
    target_post_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("posts.id", ondelete="SET NULL")
    )
    target_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
    kategori: Mapped[ReportCategory] = mapped_column(
        Enum(
            ReportCategory,
            name="report_category",
            values_callable=lambda values: [item.value for item in values],
        )
    )
    alasan: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ReportStatus] = mapped_column(
        Enum(
            ReportStatus,
            name="report_status",
            values_callable=lambda values: [item.value for item in values],
        ),
        default=ReportStatus.pending,
        server_default="menunggu_tinjauan",
    )
    tindakan: Mapped[ModerationAction] = mapped_column(
        Enum(
            ModerationAction,
            name="moderation_action",
            values_callable=lambda values: [item.value for item in values],
        ),
        default=ModerationAction.none,
        server_default="tidak_ada",
    )
    catatan_moderator: Mapped[str | None] = mapped_column(Text)
    handled_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
