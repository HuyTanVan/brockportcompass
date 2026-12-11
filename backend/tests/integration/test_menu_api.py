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


def test_menu_editor_creates_items_and_saves_a_day(client: TestClient, db: Session) -> None:
    location = Location(
        name="Menu Editor Location",
        category="campus_building",
        location=WKTElement("POINT(0 0)", srid=4326),
        source_name="synthetic-test-fixture",
    )
    db.add(location)
    db.flush()

    editor_locations = client.get("/api/v1/menus/editor/locations")
    assert editor_locations.status_code == 200
    assert any(entry["id"] == str(location.id) for entry in editor_locations.json())

    item_response = client.post(
        "/api/v1/menus/items",
        json={
            "name": "Roasted Chickpeas",
            "category": "Entree",
            "description": "Oven-roasted chickpeas.",
            "calories": 180,
            "serving_size": 150,
            "serving_unit": "g",
            "protein": 9,
            "is_vegetarian": True,
            "is_vegan": True,
            "is_gluten_free": True,
            "ingredients": [{"name": "Chickpeas", "quantity": 150, "unit": "g"}],
            "allergens": [{"name": "Sesame", "status": "May Contain"}],
        },
    )
    assert item_response.status_code == 201
    item = item_response.json()
    assert item["ingredients"][0]["name"] == "Chickpeas"
    assert item["allergens"][0] == {"name": "Sesame", "status": "May Contain"}

    saved = client.put(
        f"/api/v1/menus/{location.id}/2026-12-11",
        json={
            "meals": [
                {
                    "name": "Lunch",
                    "start_time": "11:00:00",
                    "end_time": "14:00:00",
                    "offerings": [
                        {
                            "item_id": item["id"],
                            "station": "Hot Bar",
                            "display_order": 0,
                            "price": "6.50",
                        }
                    ],
                }
            ]
        },
    )
    assert saved.status_code == 200
    menu = saved.json()
    assert menu["days"][0]["meals"][0]["start_time"] == "11:00:00"
    assert menu["days"][0]["meals"][0]["offerings"][0]["price"] == "6.50"

    removed = client.put(f"/api/v1/menus/{location.id}/2026-12-11", json={"meals": []})
    assert removed.status_code == 200
    assert removed.json()["days"] == []


def test_menu_editor_updates_item_details(client: TestClient) -> None:
    created = client.post("/api/v1/menus/items", json={"name": "Plain Rice"})
    assert created.status_code == 201

    updated = client.put(
        f"/api/v1/menus/items/{created.json()['id']}",
        json={
            "name": "Brown Rice",
            "category": "Grain",
            "calories": 215,
            "ingredients": [{"name": "Brown rice"}],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Brown Rice"
    assert updated.json()["category"] == "Grain"
    assert updated.json()["calories"] == 215
