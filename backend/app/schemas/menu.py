"""Response schemas for dining menus."""

import uuid
from datetime import date, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class MenuLocationOut(BaseModel):
    id: uuid.UUID
    name: str


class MenuItemIngredientIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    quantity: Decimal | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=30)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Ingredient name cannot be empty.")
        return normalized


class MenuItemAllergenIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    status: Literal["Contains", "May Contain", "Cross Contact Risk"]

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Allergen name cannot be empty.")
        return normalized


class MenuItemEditorIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    category: str | None = Field(default=None, max_length=100)
    description: str | None = None
    calories: int | None = Field(default=None, ge=0)
    serving_size: Decimal | None = Field(default=None, gt=0)
    serving_unit: str | None = Field(default=None, max_length=30)
    protein: Decimal | None = Field(default=None, ge=0)
    carbohydrates: Decimal | None = Field(default=None, ge=0)
    fat: Decimal | None = Field(default=None, ge=0)
    fiber: Decimal | None = Field(default=None, ge=0)
    sugar: Decimal | None = Field(default=None, ge=0)
    sodium: Decimal | None = Field(default=None, ge=0)
    is_vegetarian: bool | None = None
    is_vegan: bool | None = None
    is_gluten_free: bool | None = None
    ingredients: list[MenuItemIngredientIn] = Field(default_factory=list)
    allergens: list[MenuItemAllergenIn] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Menu item name cannot be empty.")
        return normalized


class MenuItemEditorOut(MenuItemEditorIn):
    id: uuid.UUID


class MenuOfferingEditIn(BaseModel):
    item_id: uuid.UUID
    station: str = Field(default="Uncategorized", min_length=1, max_length=100)
    display_order: int | None = None
    price: Decimal | None = Field(default=None, ge=0)


class MenuMealEditIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    start_time: time | None = None
    end_time: time | None = None
    offerings: list[MenuOfferingEditIn] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Meal name cannot be empty.")
        return normalized

    @model_validator(mode="after")
    def validate_time_range(self) -> "MenuMealEditIn":
        if self.start_time is not None and self.end_time is not None and self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class MenuDayEditIn(BaseModel):
    meals: list[MenuMealEditIn] = Field(default_factory=list)


class MenuOfferingOut(BaseModel):
    offering_id: uuid.UUID
    item_id: uuid.UUID
    name: str
    station: str
    display_order: int | None
    price: Decimal | None = None


class MenuMealOut(BaseModel):
    name: str
    start_time: time | None = None
    end_time: time | None = None
    offerings: list[MenuOfferingOut]


class MenuDayOut(BaseModel):
    service_date: date
    meals: list[MenuMealOut]


class MenuCalendarOut(BaseModel):
    location_id: uuid.UUID
    location_name: str
    start_date: date
    end_date: date
    days: list[MenuDayOut]
