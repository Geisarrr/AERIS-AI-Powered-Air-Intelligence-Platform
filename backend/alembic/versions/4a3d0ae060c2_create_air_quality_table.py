"""create_air_quality_table

Revision ID: 4a3d0ae060c2
Revises: 1a94b71904bb
Create Date: 2026-09-10 23:43:33.465832

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4a3d0ae060c2'
down_revision: Union[str, None] = '1a94b71904bb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'air_quality',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('station_id', sa.Integer(), nullable=False),
        sa.Column('pm25', sa.Float(), nullable=True),
        sa.Column('pm10', sa.Float(), nullable=True),
        sa.Column('co', sa.Float(), nullable=True),
        sa.Column('no2', sa.Float(), nullable=True),
        sa.Column('so2', sa.Float(), nullable=True),
        sa.Column('o3', sa.Float(), nullable=True),
        sa.Column('aqi', sa.Float(), nullable=True),
        sa.Column(
            'recorded_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(['station_id'], ['stations.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_air_quality_station_id'),
        'air_quality',
        ['station_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_air_quality_recorded_at'),
        'air_quality',
        ['recorded_at'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_air_quality_recorded_at'), table_name='air_quality')
    op.drop_index(op.f('ix_air_quality_station_id'), table_name='air_quality')
    op.drop_table('air_quality')
