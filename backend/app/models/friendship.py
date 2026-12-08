from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'accepted')", name="ck_friendships_status"),
        CheckConstraint("requester_id <> receiver_id", name="ck_friendships_not_self"),
        Index("ix_friendships_requester_id", "requester_id"),
        Index("ix_friendships_receiver_id", "receiver_id"),
        Index(
            "uq_friendships_pair",
            text("min(requester_id, receiver_id)"),
            text("max(requester_id, receiver_id)"),
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    receiver_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(8), default="pending", server_default="pending")
