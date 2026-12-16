"""Deterministic, explainable ranking of candidates that passed the hard constraints.

score = sum(weight_i * component_i) over the components used for this request, with weights
renormalized to sum to 1. Components:
  distance    1 at the user, falling linearly to 0 at the search radius
  budget      1 = reliable price within budget; UNKNOWN_SCORE when price is unknown
  preference  1 = cuisine/type matches; 0 = known and doesn't match; UNKNOWN_SCORE when unknown
  quality     sourced quality signal (e.g. verified rating) — none in the dataset yet
A component is dropped (None) when the request doesn't ask for it, or when no candidate has data for it.
Missing data is never a perfect score.
"""

from app.schemas.recommendation import ComponentScores, Method, Recommendation, RecommendationRequest, Weights
from app.services.recommendation.filters import Evaluation, walking_minutes

DEFAULT_WEIGHTS = Weights()
# Score for a requested component whose data is unknown: neither a match nor a mismatch.
UNKNOWN_SCORE = 0.5
NEARBY_METERS = 400

# Request terms that stand for several OSM cuisine/amenity values. Keys and values are normalized.
PREFERENCE_GROUPS: dict[str, set[str]] = {
    "asian": {"asian", "chinese", "japanese", "korean", "thai", "vietnamese", "sushi", "indian", "ramen", "noodle"},
    "coffee": {"coffee", "coffee_shop", "cafe"},
    "mexican": {"mexican", "tex_mex", "burrito", "taco"},
    "dessert": {"dessert", "ice_cream", "frozen_yogurt", "donut", "custard"},
}


def _normalize(term: str) -> str:
    return term.strip().lower().replace("-", "_").replace(" ", "_")


def _expand(term: str) -> set[str]:
    norm = _normalize(term)
    variants = {norm}
    if norm.endswith("s") and len(norm) > 3:
        variants.add(norm[:-1])  # "burgers" -> "burger", "tacos" -> "taco"
    expanded = set(variants)
    for variant in variants:
        expanded |= PREFERENCE_GROUPS.get(variant, set())
    return expanded


def preference_match(evaluation: Evaluation, preferences: list[str]) -> tuple[float | None, str | None]:
    """Returns (component score, reason code). (None, None) when no preference was given."""
    if not preferences:
        return None, None
    attributes = evaluation.candidate.attributes
    cuisines = {_normalize(c) for c in attributes.get("cuisine", [])}
    known = cuisines | ({_normalize(attributes["amenity"])} if attributes.get("amenity") else set())
    wanted = set().union(*(_expand(p) for p in preferences))
    menu_terms = set()
    for offering in evaluation.menu_offerings:
        for value in (offering.name, offering.category, offering.description):
            if value:
                normalized = _normalize(value)
                menu_terms.add(normalized)
                menu_terms.update(normalized.split("_"))
    menu_terms.update(term[:-1] for term in tuple(menu_terms) if term.endswith("s") and len(term) > 3)
    menu_match = any(
        term in menu_terms or any(label.endswith(term) for label in menu_terms)
        for term in wanted
    )
    if known & wanted or menu_match:
        return 1.0, "preference_match"
    if not cuisines and not evaluation.menu_offerings:
        return UNKNOWN_SCORE, "preference_unknown"  # type known but cuisine isn't
    return 0.0, "preference_mismatch"


def distance_suitability(distance_meters: float, radius_meters: int) -> float:
    return max(0.0, min(1.0, 1.0 - distance_meters / radius_meters))


def budget_suitability(evaluation: Evaluation) -> float | None:
    if evaluation.price == "not_requested":
        return None
    return 1.0 if evaluation.price == "within_budget" else UNKNOWN_SCORE


def _reasons(evaluation: Evaluation, request: RecommendationRequest, preference_reason: str | None) -> list[str]:
    reasons: list[str] = []
    if evaluation.candidate.distance_meters <= NEARBY_METERS:
        reasons.append("nearby")
    if evaluation.time == "possible":
        reasons.append("reachable_in_time")
    if preference_reason:
        reasons.append(preference_reason)
    if evaluation.price == "within_budget":
        reasons.append("within_budget")
    elif evaluation.price == "unknown":
        reasons.append("price_unknown")
    if request.open_now:
        reasons.append("open_now" if evaluation.opening == "open" else "hours_unknown")
    if evaluation.accessibility == "met":
        reasons.append("accessibility_met")
    elif evaluation.accessibility in ("unknown", "unverified"):
        reasons.append(f"accessibility_{evaluation.accessibility}")
    if not evaluation.candidate.verified:
        reasons.append("unverified_record")
    return reasons


def effective_weights(weights: Weights, active: set[str]) -> dict[str, float]:
    raw = {name: getattr(weights, name) for name in ("distance", "budget", "preference", "quality") if name in active}
    total = sum(raw.values())
    if total == 0:
        return {"distance": 1.0}  # every active weight is zero: fall back to distance order
    return {name: round(w / total, 6) for name, w in raw.items()}


def rank(
    evaluations: list[Evaluation], request: RecommendationRequest, method: Method
) -> tuple[list[Recommendation], dict[str, float]]:
    """Returns (recommendations best first, effective weights). Ties break on distance, then id."""
    weights = request.weights or DEFAULT_WEIGHTS
    rows = []
    for ev in evaluations:
        pref, pref_reason = preference_match(ev, request.food_preference)
        components = ComponentScores(
            distance=round(distance_suitability(ev.candidate.distance_meters, request.radius_meters), 6),
            budget=budget_suitability(ev),
            preference=pref,
            quality=None,  # no sourced quality signal in the dataset
        )
        rows.append((ev, components, pref_reason))

    if method == "distance":
        applied = {"distance": 1.0}
    else:
        active = {"distance"}
        for name in ("budget", "preference", "quality"):
            if any(getattr(c, name) is not None for _, c, _ in rows):
                active.add(name)
        applied = effective_weights(weights, active)

    results = []
    for ev, components, pref_reason in rows:
        score = sum(w * (getattr(components, name) or 0.0) for name, w in applied.items())
        c = ev.candidate
        results.append(
            Recommendation(
                location_id=c.id,
                name=c.name,
                category=c.category,
                latitude=c.latitude,
                longitude=c.longitude,
                distance_meters=round(c.distance_meters, 1),
                walking_minutes_estimate=round(walking_minutes(c.distance_meters), 1),
                score=round(score, 4),
                components=components,
                reasons=_reasons(ev, request, pref_reason),
                price_status=ev.price,
                opening_status=ev.opening,
                accessibility_status=ev.accessibility,
                verified=c.verified,
                source_url=c.source_url,
            )
        )
    results.sort(key=lambda r: (-r.score, r.distance_meters, str(r.location_id)))
    return results[: request.limit], applied
