"""Unit tests for OSM → destination record conversion. Elements below are synthetic."""

from app.services.locations.osm import element_to_record, process_overpass

COLLECTED = "2026-11-11T00:00:00+00:00"


def node(id_: int, **tags: str) -> dict:
    return {"type": "node", "id": id_, "lat": 1.5, "lon": 2.5, "tags": tags}


def test_food_node_keeps_only_source_facts() -> None:
    record = element_to_record(
        node(1, amenity="restaurant", name="Test Noodles", cuisine="chinese;noodle", **{"diet:vegan": "yes"}),
        collected_at=COLLECTED,
        source_timestamp="2026-11-10T00:00:00Z",
    )
    assert record is not None
    assert record["category"] == "food"
    assert (record["latitude"], record["longitude"]) == (1.5, 2.5)
    assert record["attributes"]["cuisine"] == ["chinese", "noodle"]
    assert record["attributes"]["diet"] == {"vegan": "yes"}
    # Not in the source → unknown, never invented.
    assert record["price_level"] is None
    assert record["opening_hours"] is None
    assert record["verified_at"] is None
    assert record["provenance"]["missing_fields"] == ["opening_hours", "price_level"]
    assert record["source_url"] == "https://www.openstreetmap.org/node/1"
    assert record["source_ref"] == "osm:node/1"


def test_opening_hours_are_preserved_raw() -> None:
    record = element_to_record(
        node(2, amenity="cafe", name="Test Cafe", opening_hours="Mo-Fr 07:00-15:00"),
        collected_at=COLLECTED,
        source_timestamp=None,
    )
    assert record is not None
    assert record["opening_hours"] == {"format": "osm", "raw": "Mo-Fr 07:00-15:00"}
    assert "opening_hours" not in record["provenance"]["missing_fields"]
    assert "cuisine" in record["provenance"]["missing_fields"]


def test_way_uses_center_coordinates() -> None:
    way = {"type": "way", "id": 3, "center": {"lat": 3.0, "lon": 4.0}, "tags": {"amenity": "library", "name": "Lib"}}
    record = element_to_record(way, collected_at=COLLECTED, source_timestamp=None)
    assert record is not None
    assert record["category"] == "library"
    assert (record["latitude"], record["longitude"]) == (3.0, 4.0)
    assert "cuisine" not in record["provenance"]["missing_fields"]


def test_unusable_elements_are_skipped() -> None:
    export = {
        "elements": [
            node(4, amenity="restaurant"),  # no name
            node(5, amenity="place_of_worship", name="Unsupported"),  # unsupported category
            {"type": "way", "id": 6, "tags": {"amenity": "cafe", "name": "No coords"}},
            node(7, amenity="fast_food", name="Keep Me"),
            node(7, amenity="fast_food", name="Keep Me"),  # duplicate
        ]
    }
    records, skipped = process_overpass(export, collected_at=COLLECTED)
    assert [r["name"] for r in records] == ["Keep Me"]
    assert skipped == 3


def test_non_food_categories() -> None:
    cases = {
        "Bank": ({"amenity": "bank"}, "service", "bank"),
        "Pharmacy": ({"shop": "chemist"}, "service", "chemist"),
        "Gym": ({"leisure": "sports_centre", "building": "university"}, "recreation", "sports_centre"),
        "Hall": ({"building": "university"}, "campus_building", "university"),
        "Dorm": ({"building": "dormitory"}, "residence", "dormitory"),
        # amenity wins over building: a library inside a university building is a library.
        "Library": ({"amenity": "library", "building": "university"}, "library", "library"),
    }
    for i, (name, (tags, category, kind)) in enumerate(cases.items()):
        record = element_to_record(node(10 + i, name=name, **tags), collected_at=COLLECTED, source_timestamp=None)
        assert record is not None, name
        assert record["category"] == category, name
        assert record["attributes"]["kind"] == kind, name
        # Price and cuisine are only tracked for food.
        assert record["provenance"]["missing_fields"] == ["opening_hours"], name


def test_unnamed_buildings_and_other_buildings_are_skipped() -> None:
    assert element_to_record(node(20, building="university"), collected_at=COLLECTED, source_timestamp=None) is None
    assert element_to_record(node(21, building="house", name="A House"), collected_at=COLLECTED, source_timestamp=None) is None
