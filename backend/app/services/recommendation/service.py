"""Recommendation pipeline: PostGIS candidates -> hard constraints -> ranking."""

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.recommendation import Recommendation, RecommendationRequest, RecommendationResponse
from app.services.locations import location_service
from app.services.recommendation import filters, ranker
from app.services.recommendation.menu_signals import offerings_by_location

# Upper bound on candidates pulled from the database before filtering.
MAX_CANDIDATES = 100


def _local_time(at: datetime | None) -> datetime:
    zone = ZoneInfo(get_settings().campus_timezone)
    if at is None:
        return datetime.now(zone)
    return at.replace(tzinfo=zone) if at.tzinfo is None else at.astimezone(zone)


SERVICE_COVERAGE_WARNING = (
    "Services cover banks, ATMs, the post office, pharmacies, clinics and grocery stores; "
    "campus offices are not classified yet."
)
RECREATION_COVERAGE_WARNING = "Recreation covers the stadium and the Tuttle athletic complex (gyms, pools, ice arena)."


def _warnings(request: RecommendationRequest, results: list[Recommendation], considered: int) -> list[str]:
    warnings: list[str] = []
    if considered == 0:
        warnings.append("No destinations found within the search radius for this request.")
    if request.intent == "find_service" and request.service_type is None:
        warnings.append(SERVICE_COVERAGE_WARNING)
    if request.intent == "find_recreation":
        warnings.append(RECREATION_COVERAGE_WARNING)
    if request.intent == "find_study_space":
        warnings.append(
            "Study spaces are the library plus buildings checked as study spaces; others may exist."
        )
    if any(r.price_status == "unknown" for r in results):
        warnings.append("Price information is not available for some results; budget fit is not confirmed.")
    if request.open_now and any(r.opening_status == "unknown" for r in results):
        warnings.append("Opening hours are unknown for some results; they may be closed.")
    if any(r.accessibility_status in ("unknown", "unverified") for r in results):
        warnings.append("Accessibility is not verified for some results.")
    if request.available_time_minutes is not None:
        warning = "Time fit uses a round-trip straight-line walking estimate; actual routes take longer."
        if request.intent == "find_food":
            warning += " Food searches also reserve 10 minutes to eat."
        warnings.append(warning)
    if any(not r.verified for r in results):
        warnings.append("Some results have not been verified by a person.")
    return warnings


def recommend(db: Session, request: RecommendationRequest) -> RecommendationResponse:
    category = filters.category_for(request.intent)
    local_time = _local_time(request.at_time)
    # Study spaces can be in any category (see filters.in_category), so don't narrow the DB query.
    query_category = None if request.intent == "find_study_space" else category
    candidates = location_service.nearby_locations(
        db,
        latitude=request.latitude,
        longitude=request.longitude,
        radius_meters=request.radius_meters,
        category=query_category,
        limit=MAX_CANDIDATES,
    )
    menu_offerings = {}
    menu_data_requested = request.intent == "find_food" and (
        request.budget is not None or bool(request.food_preference)
    )
    if menu_data_requested:
        menu_offerings = offerings_by_location(db, [candidate.id for candidate in candidates], local_time.date())
    kept, excluded = filters.apply_hard_constraints(
        candidates, request, category, local_time, menu_offerings
    )
    results, weights = ranker.rank(kept, request, request.method)
    warnings = _warnings(request, results, len(candidates))
    if menu_data_requested and len(menu_offerings) < len(candidates):
        warnings.append(
            "Menu data for this date is unavailable for some places; their food and price matches use location attributes."
        )
    return RecommendationResponse(
        method=request.method,
        intent=request.intent,
        category=category,
        effective_weights=weights,
        candidates_considered=len(candidates),
        excluded=excluded,
        recommendations=results,
        warnings=warnings,
    )
