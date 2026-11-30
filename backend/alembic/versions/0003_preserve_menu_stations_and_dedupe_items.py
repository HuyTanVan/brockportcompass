"""Preserve menu stations and prevent duplicate item names.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "menu_offerings",
        sa.Column("station", sa.String(100), server_default=sa.text("'Uncategorized'"), nullable=False),
    )
    op.drop_constraint("uq_menu_offerings_service_item", "menu_offerings", type_="unique")
    op.create_unique_constraint(
        "uq_menu_offerings_service_item_station",
        "menu_offerings",
        ["menu_service_id", "menu_item_id", "station"],
    )
    op.create_index(
        "uq_menu_items_name_normalized",
        "menu_items",
        [sa.text("lower(btrim(name))")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_menu_items_name_normalized", table_name="menu_items")
    op.drop_constraint(
        "uq_menu_offerings_service_item_station", "menu_offerings", type_="unique"
    )
    op.create_unique_constraint(
        "uq_menu_offerings_service_item", "menu_offerings", ["menu_service_id", "menu_item_id"]
    )
    op.drop_column("menu_offerings", "station")
