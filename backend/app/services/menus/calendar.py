"""Read menu data for the calendar view."""

import uuid
from collections import defaultdict
from datetime import date, datetime, time, timezone
from decimal import Decimal

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.models.menu import MealPeriod, MenuItem, MenuOffering, MenuService, OfferingPrice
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
            MealPeriod.start_time,
            MealPeriod.end_time,
            MenuOffering.id,
            MenuOffering.menu_item_id,
            MenuItem.name,
            MenuOffering.station,
            MenuOffering.display_order,
        )
        .join(MealPeriod, MealPeriod.id == MenuService.meal_period_id)
        .outerjoin(
            MenuOffering,
            and_(
                MenuOffering.menu_service_id == MenuService.id,
                MenuOffering.is_available.is_(True),
            ),
        )
        .outerjoin(MenuItem, MenuItem.id == MenuOffering.menu_item_id)
        .where(
            MealPeriod.location_id == location_id,
            MenuService.service_date >= start_date,
            MenuService.service_date <= end_date,
            MenuService.is_available.is_(True),
        )
        .order_by(
            MenuService.service_date,
            MealPeriod.name,
            MenuOffering.station,
            MenuOffering.display_order.nulls_last(),
            MenuItem.name,
        )
    ).all()

    offering_ids = {row[4] for row in rows if row[4] is not None}
    price_rows = db.execute(
        select(OfferingPrice.offering_id, OfferingPrice.price, OfferingPrice.effective_date, OfferingPrice.end_date)
        .where(
            OfferingPrice.offering_id.in_(offering_ids),
            OfferingPrice.effective_date
            <= datetime.combine(end_date, time.max, tzinfo=timezone.utc),
            or_(
                OfferingPrice.end_date.is_(None),
                OfferingPrice.end_date >= datetime.combine(start_date, time.min, tzinfo=timezone.utc),
            ),
        )
        .order_by(OfferingPrice.effective_date)
    ).all() if offering_ids else []
    prices_by_offering: dict[uuid.UUID, list[tuple[Decimal, datetime, datetime | None]]] = defaultdict(list)
    for offering_id, price, effective_date, price_end_date in price_rows:
        prices_by_offering[offering_id].append((price, effective_date, price_end_date))

    grouped: dict[date, dict[str, dict[str, object]]] = defaultdict(dict)
    for (
        service_date,
        meal_name,
        start_time,
        end_time,
        offering_id,
        item_id,
        item_name,
        station,
        display_order,
    ) in rows:
        meal = grouped[service_date].setdefault(
            meal_name,
            {"start_time": start_time, "end_time": end_time, "offerings": []},
        )
        if offering_id is None or item_id is None or item_name is None:
            continue
        start_of_day = datetime.combine(service_date, time.min, tzinfo=timezone.utc)
        end_of_day = datetime.combine(service_date, time.max, tzinfo=timezone.utc)
        applicable_prices = [
            price
            for price, effective_date, price_end_date in prices_by_offering.get(offering_id, [])
            if effective_date <= end_of_day and (price_end_date is None or price_end_date >= start_of_day)
        ]
        price = applicable_prices[-1] if applicable_prices else None
        meal["offerings"].append(
            MenuOfferingOut(
                offering_id=offering_id,
                item_id=item_id,
                name=item_name,
                station=station,
                display_order=display_order,
                price=price,
            )
        )

    days = [
        MenuDayOut(
            service_date=service_date,
            meals=[
                MenuMealOut(name=meal_name, **meal_data)
                for meal_name, meal_data in meal_map.items()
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
