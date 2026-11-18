"""Convert an Overpass API export into destination records with provenance.

Categories: food, library, service (banks, post office, pharmacies, clinics, grocery stores),
recreation (gyms, sports centres, stadiums), campus_building and residence (named buildings).

Only facts present in the OSM data are kept. Nothing is inferred: missing price, hours,
or cuisine stay missing and are listed in provenance["missing_fields"].
"""

from typing import Any

_FOOD = "restaurant|cafe|fast_food|food_court|ice_cream"
_SERVICE_AMENITY = "bank|atm|post_office|pharmacy|clinic"
_SERVICE_SHOP = "chemist|supermarket|convenience"
_RECREATION = "sports_centre|fitness_centre|stadium"

OVERPASS_QUERY_TEMPLATE = (
    "[out:json][timeout:90];("
    f'nwr(around:{{radius}},{{lat}},{{lng}})["amenity"~"^({_FOOD}|library|{_SERVICE_AMENITY})$"];'
    f'nwr(around:{{radius}},{{lat}},{{lng}})["shop"~"^({_SERVICE_SHOP})$"]["name"];'
    f'nwr(around:{{radius}},{{lat}},{{lng}})["leisure"~"^({_RECREATION})$"]["name"];'
    'nwr(around:{radius},{lat},{lng})["building"~"^(university|dormitory)$"]["name"];'
    ");out center tags;"
)

# (OSM key, value) → category. Checked in order; the first match wins, so an element tagged both
# amenity=library and building=university is a library.
_CATEGORY_RULES: tuple[tuple[str, frozenset[str], str], ...] = (
    ("amenity", frozenset(_FOOD.split("|")), "food"),
    ("amenity", frozenset({"library"}), "library"),
    ("amenity", frozenset(_SERVICE_AMENITY.split("|")), "service"),
    ("shop", frozenset(_SERVICE_SHOP.split("|")), "service"),
    ("leisure", frozenset(_RECREATION.split("|")), "recreation"),
    ("building", frozenset({"university"}), "campus_building"),
    ("building", frozenset({"dormitory"}), "residence"),
)

def classify(tags: dict[str, str]) -> tuple[str, str, str] | None:
    """Returns (category, osm key, osm value) for the first matching rule, or None if unsupported."""
    for key, values, category in _CATEGORY_RULES:
        value = tags.get(key)
        if value in values:
            return category, key, value
    return None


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
    "short_name",
    "alt_name",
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
    match = classify(tags)
    coords = _coords(element)
    if not name or match is None or coords is None:
        return None
    category, osm_key, osm_value = match

    osm_type, osm_id = element["type"], element["id"]
    # `kind` is the OSM tag that decided the category, e.g. "fast_food", "bank", "dormitory".
    attributes: dict[str, Any] = {"kind": osm_value, "osm_tag": f"{osm_key}={osm_value}"}
    if "amenity" in tags:
        attributes["amenity"] = tags["amenity"]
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
        present.pop("price_level")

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
