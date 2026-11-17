"""Unit tests for merging hand-collected CSV rows onto OSM records. Records are synthetic."""

import pytest

from app.services.locations.manual import ManualDataError, apply_manual


def osm_record(ref: str, name: str, category: str = "food") -> dict:
    return {
        "name": name,
        "category": category,
        "description": None,
        "latitude": 1.0,
        "longitude": 2.0,
        "price_level": None,
        "opening_hours": None,
        "attributes": {"kind": "cafe"},
        "source_name": "OpenStreetMap",
        "source_url": None,
        "source_ref": ref,
        "verified_at": None,
        "provenance": {"verified_fields": [], "missing_fields": ["cuisine", "opening_hours", "price_level"]},
    }


def row(ref: str, **cells: str) -> dict:
    return {"source_ref": ref, "still_exists": "yes", "source": "test", "date_checked": "11/17/2026", **cells}


def test_checked_row_is_applied_and_verified() -> None:
    records, report = apply_manual(
        [osm_record("osm:node/1", "Cafe")],
        [row("osm:node/1", correct_name="Test Cafe", hours="Mo-Fr 07:00-15:00", price_level="$$",
             cuisine="Coffee_Shop; bakery", wheelchair="Yes", typical_meal_usd="$8.50", study_space="yes")],
    )
    (r,) = records
    assert r["name"] == "Test Cafe" and r["attributes"]["osm_name"] == "Cafe"
    assert r["opening_hours"] == {"format": "osm", "raw": "Mo-Fr 07:00-15:00"}
    assert r["price_level"] == 2
    assert r["attributes"]["cuisine"] == ["coffee_shop", "bakery"]
    assert r["attributes"]["wheelchair"] == "yes"
    assert r["attributes"]["typical_meal_usd"] == 8.5
    assert r["attributes"]["study_space"] == "yes"
    assert r["verified_at"] == "2026-11-17T00:00:00+00:00"
    assert r["provenance"]["missing_fields"] == []
    assert "opening_hours" in r["provenance"]["verified_fields"]
    assert report["verified"] == ["Test Cafe"]


def test_empty_cells_never_overwrite() -> None:
    base = osm_record("osm:node/1", "Cafe")
    base["opening_hours"] = {"format": "osm", "raw": "Mo-Su 07:00-16:00"}
    (r,), _ = apply_manual([base], [row("osm:node/1")])
    assert r["opening_hours"] == {"format": "osm", "raw": "Mo-Su 07:00-16:00"}
    assert r["price_level"] is None


@pytest.mark.parametrize(
    "cells",
    [{"still_exists": "unverified"}, {"source": ""}, {"date_checked": ""}, {"still_exists": ""}],
)
def test_not_verified_without_status_source_and_date(cells: dict) -> None:
    (r,), report = apply_manual([osm_record("osm:node/1", "Cafe")], [row("osm:node/1", **cells)])
    assert r["verified_at"] is None
    assert r["provenance"]["verified_fields"] == []
    assert report["verified"] == []


def test_duplicates_and_closed_places_are_dropped() -> None:
    records, report = apply_manual(
        [osm_record("osm:node/1", "A"), osm_record("osm:node/2", "A"), osm_record("osm:node/3", "B")],
        [row("osm:node/2", still_exists="duplicate"), row("osm:node/3", still_exists="no")],
    )
    assert [r["source_ref"] for r in records] == ["osm:node/1"]
    assert len(report["dropped"]) == 2


def test_new_place_without_source_ref() -> None:
    records, report = apply_manual(
        [], [row("", name="Jitterbugs Cafe", category="food", latitude="43.21", longitude="-77.94")]
    )
    (r,) = records
    assert r["source_ref"] == "manual:jitterbugs-cafe"
    assert r["source_name"] == "Manual verification"
    assert report["added"] == ["Jitterbugs Cafe"]


@pytest.mark.parametrize(
    "cells, message",
    [
        ({"hours": "9am-5pm"}, "hours"),
        ({"price_level": "cheap"}, "price_level"),
        ({"date_checked": "yesterday"}, "date_checked"),
        ({"source_ref": "osm:node/999"}, "not in the OSM records"),
    ],
)
def test_bad_rows_fail_loudly(cells: dict, message: str) -> None:
    with pytest.raises(ManualDataError, match=message):
        apply_manual([osm_record("osm:node/1", "Cafe")], [{**row("osm:node/1"), **cells}])
