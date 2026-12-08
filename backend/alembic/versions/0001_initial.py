"""Initial tables: users, sessions, drinks, log_entries, friendships

Revision ID: 0001
Revises:
Create Date: 2026-03-10
"""
import sqlalchemy as sa
from alembic import op

from app.models import UTCDateTime

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(30), nullable=False),
        sa.Column("username_key", sa.String(30), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("bedtime", sa.String(5), nullable=False, server_default="23:00"),
        sa.CheckConstraint("length(username) BETWEEN 3 AND 30", name="ck_users_username_length"),
        sa.UniqueConstraint("username_key", name="uq_users_username_key"),
    )

    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", UTCDateTime(), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_sessions_token_hash"),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])

    op.create_table(
        "drinks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("caffeine_mg_per_100ml", sa.Float(), nullable=False),
        sa.Column("preset_sizes_ml", sa.JSON(), nullable=False),
        sa.CheckConstraint("length(name) BETWEEN 1 AND 60", name="ck_drinks_name_length"),
        sa.CheckConstraint("caffeine_mg_per_100ml > 0", name="ck_drinks_caffeine_positive"),
    )
    op.create_index("ix_drinks_owner_id", "drinks", ["owner_id"])
    op.create_index(
        "uq_drinks_catalogue_name",
        "drinks",
        ["name"],
        unique=True,
        sqlite_where=sa.text("owner_id IS NULL"),
    )

    op.create_table(
        "log_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "drink_id",
            sa.Integer(),
            sa.ForeignKey("drinks.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("size_ml", sa.Integer(), nullable=False),
        sa.Column("consumed_at", UTCDateTime(), nullable=False),
        sa.Column("caffeine_mg", sa.Float(), nullable=False),
        sa.Column("stars", sa.Integer(), nullable=True),
        sa.CheckConstraint("size_ml BETWEEN 1 AND 2000", name="ck_log_entries_size_ml"),
        sa.CheckConstraint("caffeine_mg > 0", name="ck_log_entries_caffeine_positive"),
        sa.CheckConstraint("stars IS NULL OR stars BETWEEN 1 AND 5", name="ck_log_entries_stars"),
    )
    op.create_index("ix_log_entries_drink_id", "log_entries", ["drink_id"])
    op.create_index("ix_log_entries_consumed_at", "log_entries", ["consumed_at"])
    op.create_index("ix_log_entries_user_consumed", "log_entries", ["user_id", "consumed_at"])

    op.create_table(
        "friendships",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "requester_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "receiver_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(8), nullable=False, server_default="pending"),
        sa.CheckConstraint("status IN ('pending', 'accepted')", name="ck_friendships_status"),
        sa.CheckConstraint("requester_id <> receiver_id", name="ck_friendships_not_self"),
    )
    op.create_index("ix_friendships_requester_id", "friendships", ["requester_id"])
    op.create_index("ix_friendships_receiver_id", "friendships", ["receiver_id"])
    op.create_index(
        "uq_friendships_pair",
        "friendships",
        [sa.text("min(requester_id, receiver_id)"), sa.text("max(requester_id, receiver_id)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_table("friendships")
    op.drop_table("log_entries")
    op.drop_table("drinks")
    op.drop_table("sessions")
    op.drop_table("users")
