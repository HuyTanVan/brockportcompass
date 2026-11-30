"""Response schemas for dining menus."""

import uuid
from datetime import date

from pydantic import BaseModel


class MenuLocationOut(BaseModel):
    id: uuid.UUID
    name: str


class MenuOfferingOut(BaseModel):
    item_id: uuid.UUID
    name: str
    station: str
    display_order: int | None


class MenuMealOut(BaseModel):
    name: str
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
