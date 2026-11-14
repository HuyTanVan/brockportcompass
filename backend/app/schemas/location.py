"""Pydantic schemas for destinations."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

CATEGORIES = ("food", "library")


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str
    description: str | None
    latitude: float
    longitude: float
    price_level: int | None
    opening_hours: dict[str, Any] | None
    attributes: dict[str, Any]
    source_name: str
    source_url: str | None
    verified_at: datetime | None
    # True only when a person has directly verified this record (verified_at is set).
    verified: bool


class NearbyLocationOut(LocationOut):
    distance_meters: float


class LocationList(BaseModel):
    items: list[LocationOut]
    total: int


class NearbyLocationList(BaseModel):
    items: list[NearbyLocationOut]
    radius_meters: int
