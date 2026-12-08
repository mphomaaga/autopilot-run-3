from datetime import datetime

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UTCDateTime


class LogEntry(Base):
    __tablename__ = "log_entries"
    __table_args__ = (
        CheckConstraint("size_ml BETWEEN 1 AND 2000", name="ck_log_entries_size_ml"),
        CheckConstraint("caffeine_mg > 0", name="ck_log_entries_caffeine_positive"),
        CheckConstraint("stars IS NULL OR stars BETWEEN 1 AND 5", name="ck_log_entries_stars"),
        Index("ix_log_entries_drink_id", "drink_id"),
        Index("ix_log_entries_consumed_at", "consumed_at"),
        Index("ix_log_entries_user_consumed", "user_id", "consumed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    drink_id: Mapped[int] = mapped_column(ForeignKey("drinks.id", ondelete="RESTRICT"))
    size_ml: Mapped[int]
    consumed_at: Mapped[datetime] = mapped_column(UTCDateTime)
    caffeine_mg: Mapped[float] = mapped_column(Float)
    stars: Mapped[int | None]
