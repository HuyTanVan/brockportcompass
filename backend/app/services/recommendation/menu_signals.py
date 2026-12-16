"""Menu offerings available on a recommendation date, grouped by location."""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.menu import FoodCategory, MealPeriod, MenuItem, MenuOffering, MenuService, OfferingPrice


@dataclass(frozen=True)
class MenuOfferingSignal:
    name: str
    category: str | None
    description: str | None
    price: float | None


def offerings_by_location(
    db: Session, location_ids: list[uuid.UUID], service_date: date
) -> dict[uuid.UUID, tuple[MenuOfferingSignal, ...]]:
    if not location_ids:
        return {}

    rows = db.execute(
        select(
            MealPeriod.location_id,
            MenuOffering.id,
            MenuItem.name,
            FoodCategory.name,
            MenuItem.description,
        )
        .join(MenuService, MenuService.meal_period_id == MealPeriod.id)
        .join(MenuOffering, MenuOffering.menu_service_id == MenuService.id)
        .join(MenuItem, MenuItem.id == MenuOffering.menu_item_id)
        .outerjoin(FoodCategory, FoodCategory.id == MenuItem.food_category_id)
        .where(
            MealPeriod.location_id.in_(location_ids),
            MenuService.service_date == service_date,
            MenuService.is_available.is_(True),
            MenuOffering.is_available.is_(True),
        )
    ).all()
    if not rows:
        return {}

    offering_ids = {row[1] for row in rows}
    start_of_day = datetime.combine(service_date, time.min, tzinfo=timezone.utc)
    end_of_day = datetime.combine(service_date, time.max, tzinfo=timezone.utc)
    price_rows = db.execute(
        select(
            OfferingPrice.offering_id,
            OfferingPrice.price,
            OfferingPrice.effective_date,
            OfferingPrice.end_date,
        )
        .where(
            OfferingPrice.offering_id.in_(offering_ids),
            OfferingPrice.effective_date <= end_of_day,
            or_(OfferingPrice.end_date.is_(None), OfferingPrice.end_date >= start_of_day),
        )
        .order_by(OfferingPrice.effective_date)
    ).all()

    prices: dict[uuid.UUID, float] = {}
    for offering_id, price, effective_date, price_end_date in price_rows:
        if effective_date <= end_of_day and (price_end_date is None or price_end_date >= start_of_day):
            prices[offering_id] = float(price)

    grouped: dict[uuid.UUID, list[MenuOfferingSignal]] = defaultdict(list)
    for location_id, offering_id, name, category, description in rows:
        grouped[location_id].append(
            MenuOfferingSignal(name, category, description, prices.get(offering_id))
        )
    return {location_id: tuple(items) for location_id, items in grouped.items()}
