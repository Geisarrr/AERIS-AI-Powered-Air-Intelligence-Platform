"""add users preferences and alert subscriptions

Revision ID: f4a9b7c2d1e8
Revises: d2e4f6a8b0c1
Create Date: 2026-09-16
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f4a9b7c2d1e8"
down_revision: str | None = "d2e4f6a8b0c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=512), nullable=False),
        sa.Column(
            "role", sa.String(length=20), server_default="viewer", nullable=False
        ),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('admin', 'analyst', 'viewer')", name="ck_users_role"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"])

    op.create_table(
        "user_station_preferences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("station_id", sa.Integer(), nullable=False),
        sa.Column("is_favorite", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("display_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["station_id"], ["stations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "station_id", name="uq_user_station_preference"),
    )
    op.create_index(
        op.f("ix_user_station_preferences_station_id"),
        "user_station_preferences",
        ["station_id"],
    )
    op.create_index(
        op.f("ix_user_station_preferences_user_id"),
        "user_station_preferences",
        ["user_id"],
    )

    op.create_table(
        "alert_subscriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("station_id", sa.Integer(), nullable=False),
        sa.Column(
            "minimum_severity",
            sa.String(length=20),
            server_default="medium",
            nullable=False,
        ),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "minimum_severity IN ('medium', 'high', 'critical')",
            name="ck_alert_subscriptions_minimum_severity",
        ),
        sa.ForeignKeyConstraint(["station_id"], ["stations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "station_id", name="uq_alert_subscription_user_station"
        ),
    )
    op.create_index(
        op.f("ix_alert_subscriptions_station_id"), "alert_subscriptions", ["station_id"]
    )
    op.create_index(
        op.f("ix_alert_subscriptions_user_id"), "alert_subscriptions", ["user_id"]
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_alert_subscriptions_user_id"), table_name="alert_subscriptions"
    )
    op.drop_index(
        op.f("ix_alert_subscriptions_station_id"), table_name="alert_subscriptions"
    )
    op.drop_table("alert_subscriptions")
    op.drop_index(
        op.f("ix_user_station_preferences_user_id"),
        table_name="user_station_preferences",
    )
    op.drop_index(
        op.f("ix_user_station_preferences_station_id"),
        table_name="user_station_preferences",
    )
    op.drop_table("user_station_preferences")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
