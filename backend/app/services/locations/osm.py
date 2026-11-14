"""Convert an Overpass API export into destination records with provenance.

Only facts present in the OSM data are kept. Nothing is inferred: missing price, hours,
or cuisine stay missing and are listed in provenance["missing_fields"].
"""

from typing import Any

OVERPASS_QUERY_TEMPLATE = (
    "[out:json][timeout:60];"
    "(nwr(around:{radius},{lat},{lng})"
    '["amenity"~"^(restaurant|cafe|fast_food|food_court|ice_cream|library)$"];);'
    "out center tags;"
)

AMENITY_CATEGORY = {
    "restaurant": "food",
    "cafe": "food",
    "fast_food": "food",
    "food_court": "food",
    "ice_cream": "food",
    "library": "library",
}

# OSM tags copied into attributes when present.
_ATTRIBUTE_TAGS = (
    "wheelchair",
    "takeaway",
    "delivery",
    "outdoor_seating",
    "internet_access",
    "website",
    "phone",
    "operator",
    "brand",
)
_TRACKED_FIELDS = ("cuisine", "opening_hours", "price_level")


def _split(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def _coords(element: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in element and "lon" in element:
        return element["lat"], element["lon"]
    center = element.get("center")
    if center and "lat" in center and "lon" in center:
        return center["lat"], center["lon"]
    return None


def element_to_record(
    element: dict[str, Any], *, collected_at: str, source_timestamp: str | None
) -> dict[str, Any] | None:
    """Returns a destination record, or None if the element is unusable (no name, coords, or category)."""
    tags: dict[str, str] = element.get("tags", {})
    name = tags.get("name", "").strip()
    category = AMENITY_CATEGORY.get(tags.get("amenity", ""))
    coords = _coords(element)
    if not name or category is None or coords is None:
        return None

    osm_type, osm_id = element["type"], element["id"]
    attributes: dict[str, Any] = {"amenity": tags["amenity"]}
    if "cuisine" in tags:
        attributes["cuisine"] = _split(tags["cuisine"])
    diets = {k.removeprefix("diet:"): v for k, v in tags.items() if k.startswith("diet:")}
    if diets:
        attributes["diet"] = diets
    for tag in _ATTRIBUTE_TAGS:
        if tag in tags:
            attributes[tag] = tags[tag]
    address = {k.removeprefix("addr:"): v for k, v in tags.items() if k.startswith("addr:")}
    if address:
        attributes["address"] = address

    opening_hours = {"format": "osm", "raw": tags["opening_hours"]} if "opening_hours" in tags else None
    present = {
        "cuisine": "cuisine" in tags,
        "opening_hours": opening_hours is not None,
        "price_level": False,  # OSM has no reliable price tag; never inferred.
    }
    if category != "food":
        present.pop("cuisine")

    return {
        "name": name,
        "category": category,
        "description": None,
        "latitude": coords[0],
        "longitude": coords[1],
        "price_level": None,
        "opening_hours": opening_hours,
        "attributes": attributes,
        "source_name": "OpenStreetMap",
        "source_url": f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
        "source_ref": f"osm:{osm_type}/{osm_id}",
        "verified_at": None,
        "provenance": {
            "collected_at": collected_at,
            "source_data_timestamp": source_timestamp,
            "license": "ODbL — © OpenStreetMap contributors",
            "verified_fields": [],
            "missing_fields": [f for f in _TRACKED_FIELDS if f in present and not present[f]],
        },
    }


def process_overpass(export: dict[str, Any], *, collected_at: str) -> tuple[list[dict[str, Any]], int]:
    """Returns (records sorted by name, number of skipped elements)."""
    source_timestamp = export.get("osm3s", {}).get("timestamp_osm_base")
    records: dict[str, dict[str, Any]] = {}
    skipped = 0
    for element in export.get("elements", []):
        record = element_to_record(element, collected_at=collected_at, source_timestamp=source_timestamp)
        if record is None:
            skipped += 1
        else:
            records[record["source_ref"]] = record
    return sorted(records.values(), key=lambda r: (r["name"].lower(), r["source_ref"])), skipped
