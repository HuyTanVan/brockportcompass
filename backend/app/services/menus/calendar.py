"""Read menu data for the calendar view."""

import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.models.menu import MealPeriod, MenuItem, MenuOffering, MenuService
from app.schemas.menu import MenuCalendarOut, MenuDayOut, MenuLocationOut, MenuMealOut, MenuOfferingOut


def list_menu_locations(db: Session) -> list[MenuLocationOut]:
    rows = db.execute(
        select(Location.id, Location.name)
        .join(MealPeriod, MealPeriod.location_id == Location.id)
        .join(MenuService, MenuService.meal_period_id == MealPeriod.id)
        .where(Location.is_active.is_(True), MenuService.is_available.is_(True))
        .distinct()
        .order_by(Location.name)
    ).all()
    return [MenuLocationOut(id=location_id, name=name) for location_id, name in rows]


def get_menu_calendar(
    db: Session,
    location_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> MenuCalendarOut | None:
    location = db.get(Location, location_id)
    if location is None:
        return None

    rows = db.execute(
        select(
            MenuService.service_date,
            MealPeriod.name,
            MenuOffering.menu_item_id,
            MenuItem.name,
            MenuOffering.station,
            MenuOffering.display_order,
        )
        .join(MealPeriod, MealPeriod.id == MenuService.meal_period_id)
        .join(MenuOffering, MenuOffering.menu_service_id == MenuService.id)
        .join(MenuItem, MenuItem.id == MenuOffering.menu_item_id)
        .where(
            MealPeriod.location_id == location_id,
            MenuService.service_date >= start_date,
            MenuService.service_date <= end_date,
            MenuService.is_available.is_(True),
            MenuOffering.is_available.is_(True),
        )
        .order_by(
            MenuService.service_date,
            MealPeriod.name,
            MenuOffering.station,
            MenuOffering.display_order.nulls_last(),
            MenuItem.name,
        )
    ).all()

    grouped: dict[date, dict[str, list[MenuOfferingOut]]] = defaultdict(lambda: defaultdict(list))
    for service_date, meal_name, item_id, item_name, station, display_order in rows:
        grouped[service_date][meal_name].append(
            MenuOfferingOut(
                item_id=item_id,
                name=item_name,
                station=station,
                display_order=display_order,
            )
        )

    days = [
        MenuDayOut(
            service_date=service_date,
            meals=[
                MenuMealOut(name=meal_name, offerings=offerings)
                for meal_name, offerings in meal_map.items()
            ],
        )
        for service_date, meal_map in sorted(grouped.items())
    ]
    return MenuCalendarOut(
        location_id=location.id,
        location_name=location.name,
        start_date=start_date,
        end_date=end_date,
        days=days,
    )
