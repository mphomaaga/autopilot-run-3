from sqlalchemy import JSON, CheckConstraint, Float, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Drink(Base):
    """Catalogue drinks (owner_id null) and custom drinks share this table."""

    __tablename__ = "drinks"
    __table_args__ = (
        CheckConstraint("length(name) BETWEEN 1 AND 60", name="ck_drinks_name_length"),
        CheckConstraint("caffeine_mg_per_100ml > 0", name="ck_drinks_caffeine_positive"),
        Index("ix_drinks_owner_id", "owner_id"),
        Index(
            "uq_drinks_catalogue_name",
            "name",
            unique=True,
            sqlite_where=text("owner_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    caffeine_mg_per_100ml: Mapped[float] = mapped_column(Float)
    preset_sizes_ml: Mapped[list[int]] = mapped_column(JSON)
