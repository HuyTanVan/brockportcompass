"""Destination endpoints. Thin handlers; logic lives in services/locations."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.location import LocationList, LocationOut, NearbyLocationList
from app.services.locations import location_service

router = APIRouter(prefix="/locations", tags=["locations"])

Category = Literal["food", "library"]
DbSession = Annotated[Session, Depends(get_db)]

# endpoint: /locations?category=food&limit=100&offset=0
@router.get("", response_model=LocationList)
def list_locations(
    db: DbSession,
    category: Category | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LocationList:
    items, total = location_service.list_locations(db, category=category, limit=limit, offset=offset)
    return LocationList(items=items, total=total)

# endpoint: /locations/nearby?latitude=40.7128&longitude=-74.0060&radius_meters=1500
@router.get("/nearby", response_model=NearbyLocationList)
def nearby_locations(
    db: DbSession,
    latitude: Annotated[float, Query(ge=-90, le=90)],
    longitude: Annotated[float, Query(ge=-180, le=180)],
    radius_meters: Annotated[int, Query(ge=1, le=10_000)] = 1_500,
    category: Category | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> NearbyLocationList:
    items = location_service.nearby_locations(
        db,
        latitude=latitude,
        longitude=longitude,
        radius_meters=radius_meters,
        category=category,
        limit=limit,
    )
    return NearbyLocationList(items=items, radius_meters=radius_meters)

# endpoint: /locations/{location_id}
@router.get("/{location_id}", response_model=LocationOut)
def get_location(db: DbSession, location_id: uuid.UUID) -> LocationOut:
    location = location_service.get_location(db, location_id)
    if location is None:
        raise HTTPException(status_code=404, detail="Location not found")
    return location
