"""Hard constraints, applied before ranking.

Unknown is not the same as true: when data needed for a requested constraint is missing, the
candidate is kept and labelled "unknown" — or excluded when the request is strict.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.schemas.location import NearbyLocationOut
from app.schemas.recommendation import (
    AccessibilityStatus,
    Intent,
    OpeningStatus,
    PriceStatus,
    RecommendationRequest,
    TimeStatus,
)
from app.services.recommendation import opening_hours
from app.services.recommendation.menu_signals import MenuOfferingSignal

INTENT_CATEGORY: dict[str, str | None] = {
    "find_food": "food",
    "find_study_space": "library",  # plus anything marked study_space=yes (see in_category)
    "find_service": "service",
    "find_recreation": "recreation",
    "general": None,  # any category except NOT_DESTINATIONS
}

# Places that are mapped (for search and routing) but are not something to recommend on their own:
# a residence hall or an unclassified campus building is not an answer to "where should I go?".
NOT_DESTINATIONS = frozenset({"residence", "campus_building"})

# service_type -> the record's `kind` (the OSM tag value that decided its category). ATMs count as banks:
# the dataset has bank branches, several listing an ATM.
SERVICE_KINDS: dict[str, frozenset[str]] = {
    "bank": frozenset({"bank", "atm"}),
    "pharmacy": frozenset({"chemist", "pharmacy"}),
    "post_office": frozenset({"post_office"}),
    "clinic": frozenset({"clinic", "doctors", "hospital"}),
    "grocery": frozenset({"supermarket", "convenience"}),
}


def matches_service_type(candidate: NearbyLocationOut, request: RecommendationRequest) -> bool:
    if request.service_type is None or request.intent != "find_service":
        return True
    return candidate.attributes.get("kind") in SERVICE_KINDS[request.service_type]

# Average adult walking speed (~1.4 m/s). Straight-line time is a lower bound on real walking time,
# so it can only prove a destination is unreachable, never that it is reachable.
WALKING_METERS_PER_MINUTE = 84.0
FOOD_EATING_BUFFER_MINUTES = 10

# ASSUMPTION (documented in docs/recommendation.md): typical spend per person for each price level, USD.
# Applied only to records that actually carry a price_level; none are guessed.
PRICE_LEVEL_USD: dict[int, tuple[float, float | None]] = {
    1: (0, 10),
    2: (10, 25),
    3: (25, 50),
    4: (50, None),
}


def category_for(intent: Intent) -> str | None:
    return INTENT_CATEGORY[intent]


def in_category(candidate: NearbyLocationOut, category: str | None) -> bool:
    """Whether a candidate belongs to the requested category.

    Study spaces are libraries plus any place a person marked `study_space = yes` during
    manual verification. Places only for residents (`study_space = residents`) don't count.
    """
    if category is None:
        return candidate.category not in NOT_DESTINATIONS
    if category == "library" and candidate.attributes.get("study_space") == "yes":
        return True
    return candidate.category == category


def walking_minutes(distance_meters: float) -> float:
    return distance_meters / WALKING_METERS_PER_MINUTE


def price_status(
    candidate: NearbyLocationOut,
    budget: float | None,
    menu_offerings: tuple[MenuOfferingSignal, ...] = (),
) -> PriceStatus:
    if budget is None:
        return "not_requested"
    menu_prices = [offering.price for offering in menu_offerings if offering.price is not None]
    if menu_prices:
        if any(price <= budget for price in menu_prices):
            return "within_budget"
        if len(menu_prices) == len(menu_offerings):
            return "over_budget"
        return "unknown"
    # A typical meal price a person recorded is more precise than the price-level band.
    typical = candidate.attributes.get("typical_meal_usd")
    if isinstance(typical, (int, float)):
        return "within_budget" if typical <= budget else "over_budget"
    band = PRICE_LEVEL_USD.get(candidate.price_level) if candidate.price_level is not None else None
    if band is None:
        return "unknown"
    low, high = band
    if high is not None and high <= budget:
        return "within_budget"
    if low > budget:
        return "over_budget"
    return "unknown"  # budget falls inside the band: can't tell


def opening_status(candidate: NearbyLocationOut, at: datetime) -> OpeningStatus:
    result = opening_hours.is_open(candidate.opening_hours, at)
    if result is None:
        return "unknown"
    return "open" if result else "closed"


def accessibility_status(candidate: NearbyLocationOut, requirements: list[str]) -> AccessibilityStatus:
    if not requirements:
        return "not_requested"
    statuses = []
    for requirement in requirements:  # only "wheelchair" is supported (OSM `wheelchair` tag)
        value = candidate.attributes.get(requirement)
        if value == "no":
            return "not_met"
        if value == "yes":
            statuses.append("met" if candidate.verified else "unverified")
        else:
            statuses.append("unknown")
    if "unknown" in statuses:
        return "unknown"
    if "unverified" in statuses:
        return "unverified"
    return "met"


def time_status(candidate: NearbyLocationOut, available_minutes: int | None, intent: Intent) -> TimeStatus:
    if available_minutes is None:
        return "not_requested"
    estimated_minutes = 2 * walking_minutes(candidate.distance_meters)
    if intent == "find_food":
        estimated_minutes += FOOD_EATING_BUFFER_MINUTES
    return "too_far" if estimated_minutes > available_minutes else "possible"


@dataclass(frozen=True)
class Evaluation:
    candidate: NearbyLocationOut
    price: PriceStatus
    opening: OpeningStatus
    accessibility: AccessibilityStatus
    time: TimeStatus
    excluded_by: str | None
    menu_offerings: tuple[MenuOfferingSignal, ...] = ()


def evaluate(
    candidate: NearbyLocationOut,
    request: RecommendationRequest,
    category: str | None,
    at: datetime,
    menu_offerings: tuple[MenuOfferingSignal, ...] = (),
) -> Evaluation:
    price = price_status(candidate, request.budget, menu_offerings)
    opening = opening_status(candidate, at)
    access = accessibility_status(candidate, request.accessibility_requirements)
    time = time_status(candidate, request.available_time_minutes, request.intent)
    strict = request.strict

    excluded_by: str | None = None
    if not in_category(candidate, category):
        excluded_by = "category_mismatch"
    elif not matches_service_type(candidate, request):
        excluded_by = "service_type_mismatch"
    elif time == "too_far":
        excluded_by = "beyond_available_time"
    elif request.open_now and opening == "closed":
        excluded_by = "closed"
    elif request.open_now and opening == "unknown" and strict:
        excluded_by = "hours_unknown"
    elif price == "over_budget":
        excluded_by = "over_budget"
    elif price == "unknown" and strict:
        excluded_by = "price_unknown"
    elif access == "not_met":
        excluded_by = "accessibility_not_met"
    elif access in ("unknown", "unverified") and strict:
        excluded_by = "accessibility_unverified"

    return Evaluation(candidate, price, opening, access, time, excluded_by, menu_offerings)


def apply_hard_constraints(
    candidates: list[NearbyLocationOut],
    request: RecommendationRequest,
    category: str | None,
    at: datetime,
    menu_offerings_by_location: dict[uuid.UUID, tuple[MenuOfferingSignal, ...]] | None = None,
) -> tuple[list[Evaluation], dict[str, int]]:
    """Returns (kept evaluations in input order, count of exclusions per reason)."""
    kept: list[Evaluation] = []
    excluded: dict[str, int] = {}
    for candidate in candidates:
        offerings = (menu_offerings_by_location or {}).get(candidate.id, ())
        result = evaluate(candidate, request, category, at, offerings)
        if result.excluded_by is None:
            kept.append(result)
        else:
            excluded[result.excluded_by] = excluded.get(result.excluded_by, 0) + 1
    return kept, excluded
