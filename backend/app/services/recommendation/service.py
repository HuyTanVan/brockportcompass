"""Recommendation pipeline: PostGIS candidates -> hard constraints -> ranking."""

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.recommendation import Recommendation, RecommendationRequest, RecommendationResponse
from app.services.locations import location_service
from app.services.recommendation import filters, ranker

# Upper bound on candidates pulled from the database before filtering.
MAX_CANDIDATES = 100


def _local_time(at: datetime | None) -> datetime:
    zone = ZoneInfo(get_settings().campus_timezone)
    if at is None:
        return datetime.now(zone)
    return at.replace(tzinfo=zone) if at.tzinfo is None else at.astimezone(zone)


def _warnings(request: RecommendationRequest, results: list[Recommendation], considered: int) -> list[str]:
    warnings: list[str] = []
    if considered == 0:
        warnings.append("No destinations found within the search radius for this request.")
    if request.intent == "find_service":
        warnings.append("The dataset has no campus service destinations yet.")
    if request.intent == "find_study_space":
        warnings.append("Study spaces are limited to libraries in the current dataset.")
    if any(r.price_status == "unknown" for r in results):
        warnings.append("Price information is not available for some results; budget fit is not confirmed.")
    if request.open_now and any(r.opening_status == "unknown" for r in results):
        warnings.append("Opening hours are unknown for some results; they may be closed.")
    if any(r.accessibility_status in ("unknown", "unverified") for r in results):
        warnings.append("Accessibility is not verified for some results.")
    if request.available_time_minutes is not None and results:
        warnings.append("Walking times are straight-line estimates; actual walking routes take longer.")
    if any(not r.verified for r in results):
        warnings.append("Some results have not been verified by a person.")
    return warnings


def recommend(db: Session, request: RecommendationRequest) -> RecommendationResponse:
    category = filters.category_for(request.intent)
    candidates = location_service.nearby_locations(
        db,
        latitude=request.latitude,
        longitude=request.longitude,
        radius_meters=request.radius_meters,
        category=category,
        limit=MAX_CANDIDATES,
    )
    kept, excluded = filters.apply_hard_constraints(candidates, request, category, _local_time(request.at_time))
    results, weights = ranker.rank(kept, request, request.method)
    return RecommendationResponse(
        method=request.method,
        intent=request.intent,
        category=category,
        effective_weights=weights,
        candidates_considered=len(candidates),
        excluded=excluded,
        recommendations=results,
        warnings=_warnings(request, results, len(candidates)),
    )
