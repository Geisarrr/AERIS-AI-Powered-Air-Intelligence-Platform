"""create stations table

Revision ID: 1a94b71904bb
Revises:
Create Date: 2026-09-07 16:05:33.134217

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry

# revision identifiers, used by Alembic.
revision: str = '1a94b71904bb'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_geospatial_table(
        'stations',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('region', sa.String(length=100), nullable=False),
        sa.Column('latitude', sa.Float(), nullable=False),
        sa.Column('longitude', sa.Float(), nullable=False),
        sa.Column(
            'geom',
            Geometry(
                geometry_type='POINT',
                srid=4326,
                # The spatial index is explicitly created below.
                spatial_index=False,
                from_text='ST_GeomFromEWKT',
                name='geometry',
            ),
            nullable=True,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_geospatial_index(
        'idx_stations_geom', 'stations', ['geom'],
        unique=False, postgresql_using='gist', postgresql_ops={},
    )
    op.create_index(op.f('ix_stations_code'), 'stations', ['code'], unique=True)
    op.create_index(op.f('ix_stations_region'), 'stations', ['region'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_stations_region'), table_name='stations')
    op.drop_index(op.f('ix_stations_code'), table_name='stations')
    op.drop_geospatial_index(
        'idx_stations_geom', table_name='stations',
        postgresql_using='gist', column_name='geom',
    )
    op.drop_geospatial_table('stations')
