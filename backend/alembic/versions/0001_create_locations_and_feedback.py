"""Create locations and recommendation_feedback tables.

Revision ID: 0001
Revises:
Create Date: 2026-11-11
"""

from typing import Sequence, Union

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "locations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column(
            "location",
            geoalchemy2.Geography(geometry_type="POINT", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column("price_level", sa.SmallInteger()),
        sa.Column("opening_hours", postgresql.JSONB()),
        sa.Column("attributes", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("source_name", sa.String(100), nullable=False),
        sa.Column("source_url", sa.Text()),
        sa.Column("source_ref", sa.String(100), unique=True),
        sa.Column("provenance", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_locations_category", "locations", ["category"])
    op.create_index("ix_locations_location_gist", "locations", ["location"], postgresql_using="gist")

    op.create_table(
        "recommendation_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", sa.String(100), nullable=False),
        sa.Column(
            "location_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("locations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("feedback", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "feedback IN ('selected', 'dismissed', 'helpful', 'not_helpful')",
            name="ck_recommendation_feedback_value",
        ),
    )
    op.create_index("ix_recommendation_feedback_session_id", "recommendation_feedback", ["session_id"])
    op.create_index("ix_recommendation_feedback_location_id", "recommendation_feedback", ["location_id"])


def downgrade() -> None:
    op.drop_table("recommendation_feedback")
    op.drop_table("locations")
