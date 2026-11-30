"""Add dining menus, nutrition data, and optional user dietary preferences.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _id() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def upgrade() -> None:
    op.add_column("locations", sa.Column("address", sa.String(255), nullable=True))
    op.add_column(
        "locations",
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
    )

    op.create_table(
        "meal_periods",
        _id(),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("start_time", sa.Time()),
        sa.Column("end_time", sa.Time()),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("location_id", "name", name="uq_meal_periods_location_name"),
    )
    op.create_index("ix_meal_periods_location_id", "meal_periods", ["location_id"])

    op.create_table(
        "menu_services",
        _id(),
        sa.Column("meal_period_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(["meal_period_id"], ["meal_periods.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("meal_period_id", "service_date", name="uq_menu_services_period_date"),
    )
    op.create_index("ix_menu_services_meal_period_id", "menu_services", ["meal_period_id"])

    op.create_table(
        "food_categories",
        _id(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text()),
        sa.UniqueConstraint("name", name="uq_food_categories_name"),
    )

    op.create_table(
        "menu_items",
        _id(),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("food_category_id", postgresql.UUID(as_uuid=True)),
        sa.Column("description", sa.Text()),
        sa.Column("calories", sa.Integer()),
        sa.Column("serving_size", sa.Numeric(10, 2)),
        sa.Column("serving_unit", sa.String(30)),
        sa.Column("protein", sa.Numeric(10, 2)),
        sa.Column("carbohydrates", sa.Numeric(10, 2)),
        sa.Column("fat", sa.Numeric(10, 2)),
        sa.Column("fiber", sa.Numeric(10, 2)),
        sa.Column("sugar", sa.Numeric(10, 2)),
        sa.Column("sodium", sa.Numeric(10, 2)),
        sa.Column("is_vegetarian", sa.Boolean()),
        sa.Column("is_vegan", sa.Boolean()),
        sa.Column("is_gluten_free", sa.Boolean()),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.CheckConstraint("calories IS NULL OR calories >= 0", name="ck_menu_items_calories_nonnegative"),
        sa.CheckConstraint(
            "serving_size IS NULL OR serving_size > 0", name="ck_menu_items_serving_size_positive"
        ),
        sa.ForeignKeyConstraint(["food_category_id"], ["food_categories.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_menu_items_food_category_id", "menu_items", ["food_category_id"])

    op.create_table(
        "menu_offerings",
        _id(),
        sa.Column("menu_service_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("menu_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("display_order", sa.Integer()),
        sa.ForeignKeyConstraint(["menu_service_id"], ["menu_services.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("menu_service_id", "menu_item_id", name="uq_menu_offerings_service_item"),
    )
    op.create_index("ix_menu_offerings_menu_service_id", "menu_offerings", ["menu_service_id"])
    op.create_index("ix_menu_offerings_menu_item_id", "menu_offerings", ["menu_item_id"])

    op.create_table(
        "offering_prices",
        _id(),
        sa.Column("offering_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("effective_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_date", sa.DateTime(timezone=True)),
        sa.CheckConstraint("price >= 0", name="ck_offering_prices_nonnegative"),
        sa.CheckConstraint(
            "end_date IS NULL OR end_date >= effective_date", name="ck_offering_prices_valid_dates"
        ),
        sa.ForeignKeyConstraint(["offering_id"], ["menu_offerings.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_offering_prices_offering_id", "offering_prices", ["offering_id"])

    op.create_table(
        "allergens",
        _id(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.UniqueConstraint("name", name="uq_allergens_name"),
    )

    op.create_table(
        "menu_item_allergens",
        sa.Column("menu_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("allergen_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.CheckConstraint(
            "status IN ('Contains', 'May Contain', 'Cross Contact Risk')",
            name="ck_menu_item_allergens_status",
        ),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["allergen_id"], ["allergens.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("menu_item_id", "allergen_id"),
    )

    op.create_table(
        "ingredients",
        _id(),
        sa.Column("name", sa.String(150), nullable=False),
        sa.UniqueConstraint("name", name="uq_ingredients_name"),
    )

    op.create_table(
        "menu_item_ingredients",
        sa.Column("menu_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ingredient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 2)),
        sa.Column("unit", sa.String(30)),
        sa.CheckConstraint(
            "quantity IS NULL OR quantity >= 0", name="ck_menu_item_ingredients_nonnegative"
        ),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("menu_item_id", "ingredient_id"),
    )

    op.create_table(
        "diet_types",
        _id(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.UniqueConstraint("name", name="uq_diet_types_name"),
    )

    op.create_table(
        "menu_item_diets",
        sa.Column("menu_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("diet_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["diet_type_id"], ["diet_types.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("menu_item_id", "diet_type_id"),
    )

    op.create_table(
        "user_profiles",
        _id(),
        sa.Column("name", sa.String(100)),
        sa.Column("monthly_budget", sa.Numeric(10, 2)),
        sa.Column("daily_calorie_target", sa.Integer()),
        sa.CheckConstraint(
            "monthly_budget IS NULL OR monthly_budget >= 0",
            name="ck_user_profiles_budget_nonnegative",
        ),
        sa.CheckConstraint(
            "daily_calorie_target IS NULL OR daily_calorie_target > 0",
            name="ck_user_profiles_calorie_target_positive",
        ),
    )

    op.create_table(
        "user_diets",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("diet_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["diet_type_id"], ["diet_types.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "diet_type_id"),
    )

    op.create_table(
        "user_allergens",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("allergen_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["allergen_id"], ["allergens.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "allergen_id"),
    )

    op.create_table(
        "user_preferences",
        _id(),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("preference_type", sa.String(50), nullable=False),
        sa.Column("preference_value", sa.String(150), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_profiles.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_user_preferences_user_id", "user_preferences", ["user_id"])

    op.create_table(
        "operating_hours",
        _id(),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("open_time", sa.Time()),
        sa.Column("close_time", sa.Time()),
        sa.Column("is_closed", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.CheckConstraint("day_of_week BETWEEN 1 AND 7", name="ck_operating_hours_day_range"),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_operating_hours_location_id", "operating_hours", ["location_id"])

    op.create_table(
        "nutrition_sources",
        _id(),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text()),
    )

    op.create_table(
        "menu_item_verifications",
        sa.Column("menu_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("nutrition_source_id", postgresql.UUID(as_uuid=True)),
        sa.Column("nutrition_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("allergen_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("last_updated", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["nutrition_source_id"], ["nutrition_sources.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("menu_item_id"),
    )
    op.create_index(
        "ix_menu_item_verifications_nutrition_source_id",
        "menu_item_verifications",
        ["nutrition_source_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_menu_item_verifications_nutrition_source_id", table_name="menu_item_verifications")
    op.drop_table("menu_item_verifications")
    op.drop_table("nutrition_sources")
    op.drop_index("ix_operating_hours_location_id", table_name="operating_hours")
    op.drop_table("operating_hours")
    op.drop_index("ix_user_preferences_user_id", table_name="user_preferences")
    op.drop_table("user_preferences")
    op.drop_table("user_allergens")
    op.drop_table("user_diets")
    op.drop_table("user_profiles")
    op.drop_table("menu_item_diets")
    op.drop_table("diet_types")
    op.drop_table("menu_item_ingredients")
    op.drop_table("ingredients")
    op.drop_table("menu_item_allergens")
    op.drop_table("allergens")
    op.drop_index("ix_offering_prices_offering_id", table_name="offering_prices")
    op.drop_table("offering_prices")
    op.drop_index("ix_menu_offerings_menu_item_id", table_name="menu_offerings")
    op.drop_index("ix_menu_offerings_menu_service_id", table_name="menu_offerings")
    op.drop_table("menu_offerings")
    op.drop_index("ix_menu_items_food_category_id", table_name="menu_items")
    op.drop_table("menu_items")
    op.drop_table("food_categories")
    op.drop_index("ix_menu_services_meal_period_id", table_name="menu_services")
    op.drop_table("menu_services")
    op.drop_index("ix_meal_periods_location_id", table_name="meal_periods")
    op.drop_table("meal_periods")
    op.drop_column("locations", "is_active")
    op.drop_column("locations", "address")
