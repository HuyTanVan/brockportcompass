"""Dining menus, nutrition data, and optional user dietary preferences."""

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class MealPeriod(Base):
    __tablename__ = "meal_periods"
    __table_args__ = (UniqueConstraint("location_id", "name", name="uq_meal_periods_location_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(50))
    location_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id", ondelete="CASCADE"), index=True
    )
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)


class MenuService(Base):
    __tablename__ = "menu_services"
    __table_args__ = (UniqueConstraint("meal_period_id", "service_date", name="uq_menu_services_period_date"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meal_period_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("meal_periods.id", ondelete="CASCADE"), index=True
    )
    service_date: Mapped[date] = mapped_column(Date)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class FoodCategory(Base):
    __tablename__ = "food_categories"
    __table_args__ = (UniqueConstraint("name", name="uq_food_categories_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)


class MenuItem(Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        CheckConstraint("calories IS NULL OR calories >= 0", name="ck_menu_items_calories_nonnegative"),
        CheckConstraint("serving_size IS NULL OR serving_size > 0", name="ck_menu_items_serving_size_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150))
    food_category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("food_categories.id", ondelete="SET NULL"), index=True
    )
    description: Mapped[str | None] = mapped_column(Text)
    calories: Mapped[int | None] = mapped_column(Integer)
    serving_size: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    serving_unit: Mapped[str | None] = mapped_column(String(30))
    protein: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    carbohydrates: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    fat: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    fiber: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    sugar: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    sodium: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    is_vegetarian: Mapped[bool | None] = mapped_column(Boolean)
    is_vegan: Mapped[bool | None] = mapped_column(Boolean)
    is_gluten_free: Mapped[bool | None] = mapped_column(Boolean)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class MenuOffering(Base):
    __tablename__ = "menu_offerings"
    __table_args__ = (
        UniqueConstraint(
            "menu_service_id", "menu_item_id", "station", name="uq_menu_offerings_service_item_station"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    menu_service_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("menu_services.id", ondelete="CASCADE"), index=True
    )
    menu_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("menu_items.id", ondelete="CASCADE"), index=True
    )
    station: Mapped[str] = mapped_column(
        String(100), default="Uncategorized", server_default=text("'Uncategorized'")
    )
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    display_order: Mapped[int | None] = mapped_column(Integer)


class OfferingPrice(Base):
    __tablename__ = "offering_prices"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_offering_prices_nonnegative"),
        CheckConstraint(
            "end_date IS NULL OR end_date >= effective_date", name="ck_offering_prices_valid_dates"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    offering_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("menu_offerings.id", ondelete="CASCADE"), index=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    effective_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Allergen(Base):
    __tablename__ = "allergens"
    __table_args__ = (UniqueConstraint("name", name="uq_allergens_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))


class MenuItemAllergen(Base):
    __tablename__ = "menu_item_allergens"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Contains', 'May Contain', 'Cross Contact Risk')",
            name="ck_menu_item_allergens_status",
        ),
    )

    menu_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    )
    allergen_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("allergens.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(30))


class Ingredient(Base):
    __tablename__ = "ingredients"
    __table_args__ = (UniqueConstraint("name", name="uq_ingredients_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150))


class MenuItemIngredient(Base):
    __tablename__ = "menu_item_ingredients"
    __table_args__ = (
        CheckConstraint("quantity IS NULL OR quantity >= 0", name="ck_menu_item_ingredients_nonnegative"),
    )

    menu_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    unit: Mapped[str | None] = mapped_column(String(30))


class DietType(Base):
    __tablename__ = "diet_types"
    __table_args__ = (UniqueConstraint("name", name="uq_diet_types_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))


class MenuItemDiet(Base):
    __tablename__ = "menu_item_diets"

    menu_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    )
    diet_type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("diet_types.id", ondelete="CASCADE"), primary_key=True
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint(
            "monthly_budget IS NULL OR monthly_budget >= 0", name="ck_user_profiles_budget_nonnegative"
        ),
        CheckConstraint(
            "daily_calorie_target IS NULL OR daily_calorie_target > 0",
            name="ck_user_profiles_calorie_target_positive",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(String(100))
    monthly_budget: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    daily_calorie_target: Mapped[int | None] = mapped_column(Integer)


class UserDiet(Base):
    __tablename__ = "user_diets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    diet_type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("diet_types.id", ondelete="CASCADE"), primary_key=True
    )


class UserAllergen(Base):
    __tablename__ = "user_allergens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    allergen_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("allergens.id", ondelete="CASCADE"), primary_key=True
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), index=True
    )
    preference_type: Mapped[str] = mapped_column(String(50))
    preference_value: Mapped[str] = mapped_column(String(150))


class OperatingHours(Base):
    __tablename__ = "operating_hours"
    __table_args__ = (CheckConstraint("day_of_week BETWEEN 1 AND 7", name="ck_operating_hours_day_range"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    location_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id", ondelete="CASCADE"), index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer)
    open_time: Mapped[time | None] = mapped_column(Time)
    close_time: Mapped[time | None] = mapped_column(Time)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))


class NutritionSource(Base):
    __tablename__ = "nutrition_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)


class MenuItemVerification(Base):
    __tablename__ = "menu_item_verifications"

    menu_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("menu_items.id", ondelete="CASCADE"), primary_key=True
    )
    nutrition_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("nutrition_sources.id", ondelete="SET NULL"), index=True
    )
    nutrition_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    allergen_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    last_updated: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index(
    "uq_menu_items_name_normalized",
    func.lower(func.btrim(MenuItem.name)),
    unique=True,
)
