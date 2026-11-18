"""Merge hand-collected verification rows (data/manual/*.csv) onto processed OSM records.

One CSV row per record, matched on `source_ref`. A row with an empty `source_ref` adds a new
place. Empty cells mean "unknown" and never overwrite anything.

A record is marked verified (`verified_at` set) only when the row says the place still exists
(`still_exists = yes`) and names a `source` and a `date_checked`. "Verified" means a person
checked the record against the cited source on that date. It does not mean every field is
known: unknown fields stay null.
"""

import re
from datetime import datetime, timezone
from typing import Any

from app.services.recommendation import opening_hours

CATEGORIES = frozenset({"food", "library", "service", "recreation", "campus_building", "residence"})
_DROP = frozenset({"no", "duplicate"})


class ManualDataError(ValueError):
    """A row can't be applied. The message names the row."""


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _split(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def _parse_date(value: str, where: str) -> str:
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            continue
    raise ManualDataError(f"{where}: date_checked {value!r} is not M/D/YYYY or YYYY-MM-DD")


def _parse_price_level(value: str, where: str) -> int:
    if re.fullmatch(r"\${1,4}", value):
        return len(value)
    if value in {"1", "2", "3", "4"}:
        return int(value)
    raise ManualDataError(f"{where}: price_level {value!r} must be $-$$$$ or 1-4")


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _new_record(row: dict[str, str], where: str) -> dict[str, Any]:
    name, category = _clean(row.get("name")), _clean(row.get("category"))
    if not name or category not in CATEGORIES:
        raise ManualDataError(f"{where}: a new place needs a name and a category from {sorted(CATEGORIES)}")
    try:
        lat, lng = float(_clean(row.get("latitude"))), float(_clean(row.get("longitude")))
    except ValueError as exc:
        raise ManualDataError(f"{where}: a new place needs latitude and longitude") from exc
    return {
        "name": name,
        "category": category,
        "description": None,
        "latitude": lat,
        "longitude": lng,
        "price_level": None,
        "opening_hours": None,
        "attributes": {},
        "source_name": "Manual verification",
        "source_url": None,
        "source_ref": f"manual:{_slug(name)}",
        "verified_at": None,
        "provenance": {"verified_fields": [], "missing_fields": []},
    }


def apply_row(record: dict[str, Any], row: dict[str, str], where: str) -> dict[str, Any]:
    """Returns a copy of `record` with the row's non-empty cells applied."""
    out = {**record, "attributes": dict(record.get("attributes") or {}), "provenance": dict(record.get("provenance") or {})}
    attrs, filled = out["attributes"], []

    name = _clean(row.get("correct_name"))
    if name and name != out["name"]:
        attrs["osm_name"] = out["name"]
        out["name"] = name
        filled.append("name")

    hours = _clean(row.get("hours"))
    if hours:
        if opening_hours.parse(hours) is None:
            raise ManualDataError(f"{where}: hours {hours!r} can't be parsed (see docs in opening_hours.py)")
        out["opening_hours"] = {"format": "osm", "raw": hours}
        filled.append("opening_hours")

    price = _clean(row.get("price_level"))
    if price:
        out["price_level"] = _parse_price_level(price, where)
        filled.append("price_level")

    meal = _clean(row.get("typical_meal_usd"))
    if meal:
        try:
            attrs["typical_meal_usd"] = float(meal.lstrip("$"))
        except ValueError as exc:
            raise ManualDataError(f"{where}: typical_meal_usd {meal!r} is not a number") from exc
        filled.append("typical_meal_usd")

    simple = {
        "cuisine": lambda v: [c.lower() for c in _split(v)],
        "wheelchair": lambda v: v.lower(),
        "accessibility_notes": str,
        "study_space": lambda v: v.lower(),
        "study_notes": str,
        "services_offered": _split,
        "notes": str,
    }
    for column, convert in simple.items():
        value = _clean(row.get(column))
        if value:
            attrs[column] = convert(value)
            if column != "notes":
                filled.append(column)

    status = _clean(row.get("still_exists")).lower() or "unverified"
    source, checked = _clean(row.get("source")), _clean(row.get("date_checked"))
    checked_at = _parse_date(checked, where) if checked else None
    verified = status == "yes" and bool(source) and checked_at is not None

    prov = out["provenance"]
    prov["manual"] = {"status": status, "source": source or None, "date_checked": checked_at}
    prov["verified_fields"] = sorted(set(prov.get("verified_fields", [])) | set(filled)) if verified else []
    prov["missing_fields"] = [f for f in prov.get("missing_fields", []) if f not in filled]
    if source:
        attrs["checked_source"] = source
    out["verified_at"] = checked_at if verified else None
    return out


def apply_manual(
    records: list[dict[str, Any]], rows: list[dict[str, str]]
) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    """Returns (merged records sorted by name, report of what happened)."""
    by_ref = {r["source_ref"]: r for r in records}
    report: dict[str, list[str]] = {"verified": [], "updated": [], "dropped": [], "added": []}
    seen: set[str] = set()

    for line, row in enumerate(rows, start=2):  # line 1 is the header
        ref = _clean(row.get("source_ref"))
        where = f"line {line} ({_clean(row.get('name')) or ref or 'unnamed'})"
        if ref in seen:
            raise ManualDataError(f"{where}: source_ref {ref} appears more than once")
        if ref:
            seen.add(ref)
        status = _clean(row.get("still_exists")).lower()

        if ref and ref not in by_ref:
            raise ManualDataError(f"{where}: source_ref {ref} is not in the OSM records (re-run fetch_osm?)")
        if status in _DROP:
            if ref:
                report["dropped"].append(f"{by_ref.pop(ref)['name']} ({ref}, {status})")
            continue

        base = by_ref[ref] if ref else _new_record(row, where)
        merged = apply_row(base, row, where)
        by_ref[merged["source_ref"]] = merged
        report["added" if not ref else "updated"].append(merged["name"])
        if merged["verified_at"]:
            report["verified"].append(merged["name"])

    merged_records = sorted(by_ref.values(), key=lambda r: (r["name"].lower(), r["source_ref"]))
    return merged_records, report
