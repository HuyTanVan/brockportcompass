from datetime import date
import uuid

from fastapi.testclient import TestClient
from geoalchemy2.elements import WKTElement
from sqlalchemy.orm import Session

from app.models.location import Location
from app.services.menus.importer import ParsedOffering, import_offerings


def test_menu_calendar_lists_halls_and_groups_offerings(client: TestClient, db: Session) -> None:
    location = Location(
        name="Synthetic Dining Hall",
        category="food",
        location=WKTElement("POINT(0 0)", srid=4326),
        source_name="synthetic-test-fixture",
    )
    db.add(location)
    db.flush()
    import_offerings(
        db,
        location.id,
        [
            ParsedOffering(date(2026, 11, 1), "Breakfast", "Breakfast", "Bacon", 0),
            ParsedOffering(date(2026, 11, 1), "Breakfast", "Breakfast", "Eggs", 1),
            ParsedOffering(date(2026, 11, 1), "Breakfast", "Grill", "Tofu", 0),
        ],
    )
    db.flush()

    locations = client.get("/api/v1/menus/locations")
    assert locations.status_code == 200
    assert locations.json() == [{"id": str(location.id), "name": "Synthetic Dining Hall"}]

    response = client.get(
        f"/api/v1/menus/{location.id}",
        params={"start_date": "2026-11-01", "end_date": "2026-11-30"},
    )

    assert response.status_code == 200
    day = response.json()["days"][0]
    assert day["service_date"] == "2026-11-01"
    meal = day["meals"][0]
    assert meal["name"] == "Breakfast"
    assert [(item["station"], item["name"]) for item in meal["offerings"]] == [
        ("Breakfast", "Bacon"),
        ("Breakfast", "Eggs"),
        ("Grill", "Tofu"),
    ]


def test_menu_calendar_rejects_reversed_date_range(client: TestClient) -> None:
    response = client.get(
        f"/api/v1/menus/{uuid.uuid4()}",
        params={"start_date": "2026-11-30", "end_date": "2026-11-01"},
    )
    assert response.status_code == 422
