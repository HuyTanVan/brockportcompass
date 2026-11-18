"""Idempotent import of processed destination records into the database."""

from typing import Any

from sqlalchemy import delete, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.location import Location

_UPDATABLE = (
    "name",
    "category",
    "description",
    "location",
    "price_level",
    "opening_hours",
    "attributes",
    "source_name",
    "source_url",
    "provenance",
    "verified_at",
)


def _row(record: dict[str, Any]) -> dict[str, Any]:
    lat, lng = float(record["latitude"]), float(record["longitude"])
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValueError(f"Invalid coordinates for {record.get('source_ref')}: {lat}, {lng}")
    if not record.get("source_ref"):
        raise ValueError(f"Record {record.get('name')!r} has no source_ref")
    return {
        "name": record["name"],
        "category": record["category"],
        "description": record.get("description"),
        "location": f"SRID=4326;POINT({lng} {lat})",
        "price_level": record.get("price_level"),
        "opening_hours": record.get("opening_hours"),
        "attributes": record.get("attributes") or {},
        "source_name": record["source_name"],
        "source_url": record.get("source_url"),
        "source_ref": record["source_ref"],
        "provenance": record.get("provenance") or {},
        "verified_at": record.get("verified_at"),
    }


def import_records(db: Session, records: list[dict[str, Any]]) -> int:
    """Upserts records keyed on source_ref. Returns the number of rows written."""
    if not records:
        return 0
    rows = [_row(r) for r in records]
    stmt = insert(Location).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Location.source_ref],
        set_={**{col: stmt.excluded[col] for col in _UPDATABLE}, "updated_at": func.now()},
    )
    db.execute(stmt)
    db.commit()
    return len(rows)


def prune_missing(db: Session, keep_source_refs: set[str]) -> list[str]:
    """Deletes locations whose source_ref is not in `keep_source_refs`. Returns the deleted names."""
    stmt = delete(Location).where(Location.source_ref.not_in(keep_source_refs)).returning(Location.name)
    names = list(db.execute(stmt).scalars())
    db.commit()
    return names
