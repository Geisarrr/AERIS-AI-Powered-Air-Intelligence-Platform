"""add_air_quality_station_time_unique_constraint

Revision ID: 7c8fd0a1b2e3
Revises: 4a3d0ae060c2
Create Date: 2026-09-16
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = "7c8fd0a1b2e3"
down_revision: Union[str, None] = "4a3d0ae060c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    duplicate_count = op.get_bind().execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM (
                SELECT station_id, recorded_at
                FROM air_quality
                GROUP BY station_id, recorded_at
                HAVING COUNT(*) > 1
            ) AS duplicate_observations
            """
        )
    ).scalar_one()
    if duplicate_count:
        raise RuntimeError(
            "Cannot add uq_air_quality_station_recorded_at while duplicate "
            "station_id + recorded_at observations exist. Resolve them first."
        )

    op.create_unique_constraint(
        "uq_air_quality_station_recorded_at",
        "air_quality",
        ["station_id", "recorded_at"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_air_quality_station_recorded_at",
        "air_quality",
        type_="unique",
    )
