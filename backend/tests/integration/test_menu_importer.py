from datetime import date

from geoalchemy2.elements import WKTElement
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.models.menu import MealPeriod, MenuItem, MenuOffering, MenuService
from app.services.menus.importer import ParsedOffering, import_offerings


def test_import_reuses_items_and_is_idempotent(db: Session) -> None:
    location = Location(
        name="Synthetic Dining Hall",
        category="food",
        location=WKTElement("POINT(0 0)", srid=4326),
        source_name="synthetic-test-fixture",
    )
    db.add(location)
    db.flush()

    offerings = [
        ParsedOffering(date(2026, 11, 1), "Breakfast", "Grill", "Burger"),
        ParsedOffering(date(2026, 11, 2), "Lunch", "Grill", " burger "),
        ParsedOffering(date(2026, 11, 2), "Lunch", "Salad Bar", "Burger"),
    ]

    first = import_offerings(db, location.id, offerings)
    existing = db.scalar(select(MenuOffering))
    assert existing is not None
    existing.display_order = None
    db.flush()
    second = import_offerings(db, location.id, offerings)
    third = import_offerings(db, location.id, offerings)

    assert (first.new_items, first.new_services, first.new_offerings) == (1, 2, 3)
    assert (second.new_items, second.new_services, second.new_offerings, second.updated_offerings) == (
        0,
        0,
        0,
        1,
    )
    assert (third.new_items, third.new_services, third.new_offerings, third.updated_offerings) == (0, 0, 0, 0)
    assert len(db.scalars(select(MenuItem)).all()) == 1
    assert len(db.scalars(select(MealPeriod)).all()) == 2
    assert len(db.scalars(select(MenuService)).all()) == 2
    assert len(db.scalars(select(MenuOffering)).all()) == 3
