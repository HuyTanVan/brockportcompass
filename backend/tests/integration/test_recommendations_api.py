"""Integration tests for POST /recommendations against a real PostGIS test database.

All records are SYNTHETIC test fixtures placed near 0°N 0°E — not real destinations.
"""

from datetime import date, datetime, timezone
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.models.menu import FoodCategory, MealPeriod, MenuItem, MenuOffering, MenuService, OfferingPrice
from app.services.locations.importer import import_records
from app.services.recommendation.service import SERVICE_COVERAGE_WARNING


def synthetic(ref: str, name: str, lng: float, category: str = "food", **extra: Any) -> dict[str, Any]:
    return {
        "name": name,
        "category": category,
        "latitude": 0.0,
        "longitude": lng,
        "attributes": {"synthetic": True, **extra.pop("attributes", {})},
        "source_name": "synthetic-test-fixture",
        "source_ref": f"test:{ref}",
        "provenance": {"note": "synthetic test data"},
        **extra,
    }


FIXTURES = [
    synthetic("burger", "Synthetic Burger", 0.001, attributes={"amenity": "fast_food", "cuisine": ["burger"]}),  # ~111 m
    synthetic("pizza", "Synthetic Pizza", 0.006, attributes={"amenity": "restaurant", "cuisine": ["pizza"]}),  # ~667 m
    synthetic(
        "cafe",
        "Synthetic Cafe",
        0.003,  # ~334 m
        attributes={"amenity": "cafe"},
        opening_hours={"format": "osm", "raw": "Mo-Fr 08:00-17:00"},
    ),
    synthetic("lib", "Synthetic Library", 0.002, category="library"),
    synthetic("far", "Synthetic Far", 0.050),  # ~5.5 km, outside default radius
]

BASE = {"latitude": 0.0, "longitude": 0.0}


def test_distance_baseline(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post("/api/v1/recommendations", json={**BASE, "method": "distance"}).json()
    assert [r["name"] for r in body["recommendations"]] == ["Synthetic Burger", "Synthetic Cafe", "Synthetic Pizza"]
    assert body["category"] == "food"
    assert body["candidates_considered"] == 3  # library filtered by category, far one outside radius
    assert body["effective_weights"] == {"distance": 1.0}


def test_weighted_preference_and_explanations(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post("/api/v1/recommendations", json={**BASE, "food_preference": ["pizza"]}).json()
    top = body["recommendations"][0]
    assert top["name"] == "Synthetic Pizza"
    assert "preference_match" in top["reasons"] and "unverified_record" in top["reasons"]
    assert set(top["components"]) == {"distance", "budget", "preference", "quality"}
    assert top["components"]["quality"] is None
    assert "Some results have not been verified by a person." in body["warnings"]


def test_current_menu_items_inform_food_preference_and_budget(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    cafe = db.scalar(select(Location).where(Location.source_ref == "test:cafe"))
    assert cafe is not None
    category = FoodCategory(name="Entree")
    db.add(category)
    db.flush()
    item = MenuItem(name="Cheese Pizza", food_category_id=category.id)
    period = MealPeriod(name="Lunch", location_id=cafe.id)
    db.add_all([item, period])
    db.flush()
    service = MenuService(meal_period_id=period.id, service_date=date(2026, 11, 16))
    db.add(service)
    db.flush()
    offering = MenuOffering(menu_service_id=service.id, menu_item_id=item.id)
    db.add(offering)
    db.flush()
    db.add(
        OfferingPrice(
            offering_id=offering.id,
            price=12,
            effective_date=datetime(2026, 11, 1, tzinfo=timezone.utc),
        )
    )
    db.flush()

    response = client.post(
        "/api/v1/recommendations",
        json={
            **BASE,
            "food_preference": ["pizza"],
            "budget": 15,
            "at_time": "2026-11-16T12:00:00-05:00",
        },
    )
    assert response.status_code == 200, response.text
    results = {result["name"]: result for result in response.json()["recommendations"]}
    assert "preference_match" in results["Synthetic Cafe"]["reasons"]
    assert results["Synthetic Cafe"]["price_status"] == "within_budget"
    assert any("Menu data for this date is unavailable" in warning for warning in response.json()["warnings"])

    next_day = client.post(
        "/api/v1/recommendations",
        json={
            **BASE,
            "food_preference": ["pizza"],
            "budget": 15,
            "at_time": "2026-11-17T12:00:00-05:00",
        },
    )
    next_day_cafe = next(
        result for result in next_day.json()["recommendations"] if result["name"] == "Synthetic Cafe"
    )
    assert "preference_unknown" in next_day_cafe["reasons"]
    assert next_day_cafe["price_status"] == "unknown"


def test_food_time_allows_for_round_trip_only(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post(
        "/api/v1/recommendations",
        json={**BASE, "available_time_minutes": 10, "food_preference": ["pizza"]},
    ).json()

    assert "Synthetic Pizza" not in [r["name"] for r in body["recommendations"]]
    assert body["excluded"] == {"beyond_available_time": 1}
    assert any("round-trip straight-line walking estimate" in warning for warning in body["warnings"])
    assert all("eat" not in warning for warning in body["warnings"])


def test_open_now_with_fixed_time_and_strict(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    saturday = "2026-11-21T12:00:00"
    body = client.post("/api/v1/recommendations", json={**BASE, "open_now": True, "at_time": saturday}).json()
    assert "Synthetic Cafe" not in [r["name"] for r in body["recommendations"]]
    assert body["excluded"] == {"closed": 1}
    assert any("Opening hours are unknown" in w for w in body["warnings"])

    monday = "2026-11-16T12:00:00"
    body = client.post(
        "/api/v1/recommendations", json={**BASE, "open_now": True, "strict": True, "at_time": monday}
    ).json()
    assert [r["name"] for r in body["recommendations"]] == ["Synthetic Cafe"]
    assert body["excluded"] == {"hours_unknown": 2}


def test_study_space_and_service_intents(client: TestClient, db: Session) -> None:
    import_records(db, FIXTURES)
    body = client.post("/api/v1/recommendations", json={**BASE, "intent": "find_study_space"}).json()
    assert [r["name"] for r in body["recommendations"]] == ["Synthetic Library"]

    body = client.post("/api/v1/recommendations", json={**BASE, "intent": "find_service"}).json()
    assert body["recommendations"] == []
    assert SERVICE_COVERAGE_WARNING in body["warnings"]


def test_invalid_requests_rejected(client: TestClient) -> None:
    for payload in (
        {"latitude": 100, "longitude": 0},
        {**BASE, "budget": -5},
        {**BASE, "limit": 0},
        {**BASE, "method": "magic"},
        {**BASE, "weights": {"distance": 0.9, "budget": 0.9, "preference": 0, "quality": 0}},
    ):
        assert client.post("/api/v1/recommendations", json=payload).status_code == 422
