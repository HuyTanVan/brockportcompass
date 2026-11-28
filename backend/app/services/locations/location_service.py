"""Destination queries backed by PostGIS. Distances are computed by PostGIS on the geography type."""

import uuid
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.schemas.location import LocationOut, NearbyLocationOut

_LAT = func.ST_Y(func.cast(Location.location, Geometry)).label("latitude")
_LNG = func.ST_X(func.cast(Location.location, Geometry)).label("longitude")


# This code defines a service for querying destination locations from a PostGIS-enabled database. It provides
# functions to list locations, get a specific location by ID, and find nearby locations within a specified radius.
# The code uses SQLAlchemy for database interactions and GeoAlchemy2 for handling geographic data types. 
# It also includes utility functions to convert latitude and longitude into PostGIS points and to extract 
# relevant fields from the Location model for output.

def _point(latitude: float, longitude: float) -> Any:
    return func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326).cast(
        Location.location.type
    )


def _fields(loc: Location, latitude: float, longitude: float) -> dict[str, Any]:
    return {
        "id": loc.id,
        "name": loc.name,
        "category": loc.category,
        "description": loc.description,
        "latitude": latitude,
        "longitude": longitude,
        "price_level": loc.price_level,
        "opening_hours": loc.opening_hours,
        "attributes": loc.attributes or {},
        "source_name": loc.source_name,
        "source_url": loc.source_url,
        "verified_at": loc.verified_at,
        "verified": loc.verified_at is not None,
    }


def _base_query(category: str | None) -> Select[Any]:
    query = select(Location, _LAT, _LNG)
    if category:
        query = query.where(Location.category == category)
    return query


def list_locations(
    db: Session, *, category: str | None, limit: int, offset: int
) -> tuple[list[LocationOut], int]:
    total_query = select(func.count()).select_from(Location)
    if category:
        total_query = total_query.where(Location.category == category)
    total = db.execute(total_query).scalar_one()

    rows = db.execute(
        _base_query(category).order_by(Location.name, Location.id).limit(limit).offset(offset)
    ).all()
    return [LocationOut(**_fields(loc, lat, lng)) for loc, lat, lng in rows], total


def get_location(db: Session, location_id: uuid.UUID) -> LocationOut | None:
    row = db.execute(_base_query(None).where(Location.id == location_id)).first()
    if row is None:
        return None
    loc, lat, lng = row
    return LocationOut(**_fields(loc, lat, lng))


def nearby_locations(
    db: Session,
    *,
    latitude: float,
    longitude: float,
    radius_meters: int,
    category: str | None,
    limit: int,
) -> list[NearbyLocationOut]:
    """Destinations within radius_meters (straight-line), nearest first. Uses the GiST index."""
    origin = _point(latitude, longitude)
    distance = func.ST_Distance(Location.location, origin).label("distance_meters")
    query = (
        _base_query(category)
        .add_columns(distance)
        .where(func.ST_DWithin(Location.location, origin, radius_meters))
        .order_by(distance, Location.id)
        .limit(limit)
    )
    return [
        NearbyLocationOut(**_fields(loc, lat, lng), distance_meters=dist)
        for loc, lat, lng, dist in db.execute(query).all()
    ]
