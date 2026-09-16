"""add_air_quality_provenance

Revision ID: d2e4f6a8b0c1
Revises: 7c8fd0a1b2e3
Create Date: 2026-09-16
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d2e4f6a8b0c1"
down_revision: str | None = "7c8fd0a1b2e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "air_quality",
        sa.Column(
            "source",
            sa.String(length=100),
            server_default="unknown",
            nullable=False,
        ),
    )
    op.add_column(
        "air_quality",
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(op.f("ix_air_quality_source"), "air_quality", ["source"])


def downgrade() -> None:
    op.drop_index(op.f("ix_air_quality_source"), table_name="air_quality")
    op.drop_column("air_quality", "ingested_at")
    op.drop_column("air_quality", "source")
