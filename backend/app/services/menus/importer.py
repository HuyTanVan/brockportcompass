"""Parse dining-hall CSV exports and insert their menu offerings."""

import csv
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import TextIO
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.models.menu import MealPeriod, MenuItem, MenuOffering, MenuService

_MEAL_PERIODS = {
    "breakfast": "Breakfast",
    "brunch": "Brunch",
    "lunch": "Lunch",
    "dinner": "Dinner",
    "late night": "Late Night",
}
_BULLET = re.compile(r"^[-*•]\s+")
_DATE_FORMATS = ("%m/%d/%y", "%m/%d/%Y", "%Y-%m-%d")


@dataclass(frozen=True)
class ParsedOffering:
    service_date: date
    meal_period: str
    station: str
    item_name: str
    display_order: int = 0


@dataclass(frozen=True)
class ImportSummary:
    new_items: int
    new_services: int
    new_offerings: int
    updated_offerings: int = 0


def normalize_name(value: str) -> str:
    """Normalize capitalization and whitespace for catalog matching."""
    normalized = unicodedata.normalize("NFKC", value)
    return " ".join(normalized.split()).casefold()


def _display_name(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split())


def parse_cell(value: str) -> list[tuple[str, str]]:
    """Return (station, item name) pairs from one multiline spreadsheet cell."""
    station = "Uncategorized"
    parsed: list[tuple[str, str]] = []

    for raw_line in value.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        bullet = _BULLET.match(line)
        if bullet:
            item_name = _display_name(line[bullet.end() :])
            if item_name:
                parsed.append((station, item_name))
            continue
        station = _display_name(line.rstrip(":")) or "Uncategorized"

    return parsed


def _parse_date(value: str, row_number: int) -> date:
    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), date_format).date()
        except ValueError:
            pass
    raise ValueError(f"CSV row {row_number}: unsupported or invalid date {value!r}")


def parse_menu_csv_stream(stream: TextIO) -> list[ParsedOffering]:
    """Parse rows whose first column is the service date and meal columns contain station lists."""
    rows = list(csv.reader(stream))
    header_index = None
    meal_columns: list[tuple[int, str]] = []

    for index, row in enumerate(rows):
        found = [
            (column, _MEAL_PERIODS[cell.strip().casefold()])
            for column, cell in enumerate(row)
            if cell.strip().casefold() in _MEAL_PERIODS
        ]
        if found:
            header_index = index
            meal_columns = found
            break

    if header_index is None:
        raise ValueError("CSV has no header row containing a supported meal period")

    period_names = [period for _, period in meal_columns]
    if len(period_names) != len(set(period_names)):
        raise ValueError("CSV header contains a duplicate meal-period column")

    header = rows[header_index]
    date_column = next(
        (index for index, value in enumerate(header) if value.strip().casefold() == "date"),
        0,
    )
    offerings: list[ParsedOffering] = []

    for row_index, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        date_value = row[date_column].strip() if date_column < len(row) else ""
        cells = [(period, row[column] if column < len(row) else "") for column, period in meal_columns]
        if not date_value and not any(value.strip() for _, value in cells):
            continue
        if not date_value:
            raise ValueError(f"CSV row {row_index}: menu data has no date")

        service_date = _parse_date(date_value, row_index)
        for meal_period, cell in cells:
            for display_order, (station, item_name) in enumerate(parse_cell(cell)):
                if len(item_name) > 150:
                    raise ValueError(f"CSV row {row_index}: item name exceeds 150 characters: {item_name!r}")
                if len(station) > 100:
                    raise ValueError(f"CSV row {row_index}: station name exceeds 100 characters: {station!r}")
                offerings.append(ParsedOffering(service_date, meal_period, station, item_name, display_order))

    if not offerings:
        raise ValueError("CSV contains no menu items")
    return offerings


def parse_menu_csv(path: Path) -> list[ParsedOffering]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return parse_menu_csv_stream(stream)


def find_location(db: Session, location_identifier: str) -> Location:
    """Resolve an exact location UUID or case/whitespace-insensitive name."""
    try:
        location_id = UUID(location_identifier)
    except ValueError:
        normalized = normalize_name(location_identifier)
        matches = [
            location
            for location in db.scalars(select(Location)).all()
            if normalize_name(location.name) == normalized
        ]
        if not matches:
            raise ValueError(
                f"No existing location matches {location_identifier!r}; use a location name or UUID"
            )
        if len(matches) > 1:
            raise ValueError(f"Location name {location_identifier!r} is ambiguous; use its UUID")
        return matches[0]

    location = db.get(Location, location_id)
    if location is None:
        raise ValueError(f"No existing location has UUID {location_identifier}")
    return location


def import_offerings(
    db: Session,
    location_id: UUID,
    offerings: Sequence[ParsedOffering],
) -> ImportSummary:
    """Insert parsed offerings idempotently; reuse catalog items across days and locations."""
    if not offerings:
        return ImportSummary(0, 0, 0, 0)

    period_names = sorted({offering.meal_period for offering in offerings})
    periods = db.scalars(select(MealPeriod).where(MealPeriod.location_id == location_id)).all()
    period_by_name: dict[str, MealPeriod] = {}
    for period in periods:
        key = normalize_name(period.name)
        if key in period_by_name:
            raise ValueError(f"Duplicate meal periods exist for location {location_id}: {period.name!r}")
        period_by_name[key] = period

    for period_name in period_names:
        key = normalize_name(period_name)
        if key not in period_by_name:
            period = MealPeriod(name=period_name, location_id=location_id)
            db.add(period)
            period_by_name[key] = period
    db.flush()

    required_periods = {
        period_by_name[normalize_name(offering.meal_period)].id for offering in offerings
    }
    service_dates = {offering.service_date for offering in offerings}
    services = db.scalars(
        select(MenuService).where(
            MenuService.meal_period_id.in_(required_periods),
            MenuService.service_date.in_(service_dates),
        )
    ).all()
    service_by_key = {(service.meal_period_id, service.service_date): service for service in services}

    new_services = 0
    for offering in offerings:
        period_id = period_by_name[normalize_name(offering.meal_period)].id
        service_key = (period_id, offering.service_date)
        if service_key not in service_by_key:
            service = MenuService(meal_period_id=period_id, service_date=offering.service_date)
            db.add(service)
            service_by_key[service_key] = service
            new_services += 1
    db.flush()

    item_by_name: dict[str, MenuItem] = {}
    for item in db.scalars(select(MenuItem)).all():
        key = normalize_name(item.name)
        if key in item_by_name:
            raise ValueError(f"Duplicate menu catalog items exist after normalization: {item.name!r}")
        item_by_name[key] = item

    new_items = 0
    for offering in offerings:
        key = normalize_name(offering.item_name)
        if key not in item_by_name:
            item = MenuItem(name=_display_name(offering.item_name))
            db.add(item)
            item_by_name[key] = item
            new_items += 1
    db.flush()

    service_ids = {service.id for service in service_by_key.values()}
    existing_offerings = db.scalars(
        select(MenuOffering).where(MenuOffering.menu_service_id.in_(service_ids))
    ).all()
    offerings_by_key = {
        (offering.menu_service_id, offering.menu_item_id, normalize_name(offering.station)): offering
        for offering in existing_offerings
    }

    new_offerings = 0
    updated_offerings = 0
    processed_keys: set[tuple[UUID, UUID, str]] = set()
    for offering in offerings:
        period = period_by_name[normalize_name(offering.meal_period)]
        service = service_by_key[(period.id, offering.service_date)]
        item = item_by_name[normalize_name(offering.item_name)]
        station = _display_name(offering.station) or "Uncategorized"
        offering_key = (service.id, item.id, normalize_name(station))
        if offering_key in processed_keys:
            continue
        processed_keys.add(offering_key)

        existing = offerings_by_key.get(offering_key)
        if existing is None:
            new_offering = MenuOffering(
                menu_service_id=service.id,
                menu_item_id=item.id,
                station=station,
                display_order=offering.display_order,
            )
            db.add(new_offering)
            offerings_by_key[offering_key] = new_offering
            new_offerings += 1
        elif existing.display_order != offering.display_order:
            existing.display_order = offering.display_order
            updated_offerings += 1

    return ImportSummary(new_items, new_services, new_offerings, updated_offerings)
