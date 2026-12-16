"""Pydantic schemas for POST /api/v1/recommendations (structured constraints in, explainable ranking out)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Intent = Literal["find_food", "find_study_space", "find_service", "find_recreation", "general"]
# Narrows find_service. Each maps to OSM kinds in recommendation/filters.py (SERVICE_KINDS).
ServiceType = Literal["bank", "pharmacy", "post_office", "clinic", "grocery"]
Method = Literal["weighted", "distance"]
PriceStatus = Literal["not_requested", "within_budget", "over_budget", "unknown"]
OpeningStatus = Literal["open", "closed", "unknown"]
AccessibilityStatus = Literal["not_requested", "met", "not_met", "unverified", "unknown"]
TimeStatus = Literal["not_requested", "possible", "too_far"]


class Weights(BaseModel):
    """Ranking weights. Must be non-negative and sum to 1. Defaults are documented in docs/recommendation.md."""

    distance: float = Field(0.4, ge=0, le=1)
    budget: float = Field(0.2, ge=0, le=1)
    preference: float = Field(0.3, ge=0, le=1)
    quality: float = Field(0.1, ge=0, le=1)

    @model_validator(mode="after")
    def _sum_to_one(self) -> "Weights":
        total = self.distance + self.budget + self.preference + self.quality
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights must sum to 1 (got {total:.4f})")
        return self


class RecommendationRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    intent: Intent = "find_food"
    budget: float | None = Field(None, ge=0, le=1000, description="Maximum spend in USD")
    available_time_minutes: int | None = Field(
        None,
        ge=1,
        le=600,
        description="Total outing time. Filters allow for a round-trip walk and reserve 10 minutes for food.",
    )
    food_preference: list[str] = Field(default_factory=list, max_length=10)
    service_type: ServiceType | None = Field(None, description="Only for find_service: the kind of service wanted.")
    open_now: bool | None = None
    accessibility_requirements: list[Literal["wheelchair"]] = Field(default_factory=list, max_length=5)
    strict: bool = Field(
        False,
        description="If true, destinations whose data is unknown for a requested constraint are excluded "
        "instead of being kept and labelled.",
    )
    radius_meters: int = Field(2_000, ge=1, le=10_000)
    limit: int = Field(5, ge=1, le=20)
    method: Method = "weighted"
    weights: Weights | None = None
    at_time: datetime | None = Field(
        None,
        description="Evaluate opening hours and date-specific menus at this time instead of now "
        "(for testing/evaluation). A time without a zone is taken as campus local time.",
    )

    @field_validator("food_preference")
    @classmethod
    def _clean_preferences(cls, value: list[str]) -> list[str]:
        cleaned = [v.strip() for v in value if v.strip()]
        if any(len(v) > 50 for v in cleaned):
            raise ValueError("each food preference must be at most 50 characters")
        return cleaned


class ComponentScores(BaseModel):
    """Each in [0, 1]. None = not requested, or no data. Which ones count toward the score is in effective_weights."""

    distance: float
    budget: float | None
    preference: float | None
    quality: float | None


class Recommendation(BaseModel):
    location_id: uuid.UUID
    name: str
    category: str
    latitude: float
    longitude: float
    distance_meters: float
    # Straight-line distance at walking speed: a lower bound, real routes are longer.
    walking_minutes_estimate: float
    score: float
    components: ComponentScores
    reasons: list[str]
    price_status: PriceStatus
    opening_status: OpeningStatus
    accessibility_status: AccessibilityStatus
    verified: bool
    source_url: str | None


class RecommendationResponse(BaseModel):
    method: Method
    intent: Intent
    category: str | None
    # Weights actually applied after dropping unused components (renormalized to sum to 1).
    effective_weights: dict[str, float]
    candidates_considered: int
    # Number of candidates removed by each hard constraint.
    excluded: dict[str, int]
    recommendations: list[Recommendation]
    warnings: list[str]
