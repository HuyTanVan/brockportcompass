"""Chat pipeline: message -> LLM intent (validated) -> merge with session context -> recommendations.

The LLM only extracts constraints. Searching, filtering, ranking and every fact in the reply come from
the database and the deterministic recommendation service. Replies are templates, not LLM text.
"""

import uuid

from sqlalchemy.orm import Session

from app.schemas.chat import ChatRequest, ChatResponse, Constraints
from app.schemas.recommendation import Recommendation, RecommendationRequest, Weights
from app.services.conversation.context_manager import SessionStore, merge
from app.services.llm.intent_extractor import IntentExtractor, InvalidLLMOutputError
from app.services.recommendation import service as recommendation_service

# Used when the student asks for somewhere closer: distance dominates, other signals still count.
CLOSER_WEIGHTS = Weights(distance=0.7, budget=0.1, preference=0.15, quality=0.05)

UNCLEAR_REPLY = "Sorry, I couldn't understand that. Could you say what you're looking for, like food or a place to study?"
NO_LOCATION_REPLY = "Share your location or pick a spot on the map, and I'll find options near you."

_INTENT_NOUN = {
    "find_food": "places to eat",
    "find_study_space": "study spaces",
    "find_service": "campus services",
    "general": "places",
}


def _describe(c: Constraints) -> str:
    parts = []
    if c.food_preference:
        parts.append(" / ".join(c.food_preference))
    if c.budget is not None:
        parts.append(f"under ${c.budget:g}")
    if c.available_time_minutes is not None:
        parts.append(f"within {c.available_time_minutes} min")
    if c.open_now:
        parts.append("open now")
    if c.accessibility_requirements:
        parts.append("wheelchair accessible")
    if c.prefer_closer:
        parts.append("closer to you")
    return f" ({', '.join(parts)})" if parts else ""


def _reply(c: Constraints, results: list[Recommendation]) -> str:
    noun = _INTENT_NOUN[c.intent]
    if not results:
        return f"I couldn't find any {noun} matching that{_describe(c)}. Try relaxing a constraint."
    top = results[0]
    return (
        f"Here are {len(results)} {noun}{_describe(c)}. "
        f"Closest match: {top.name}, about {top.distance_meters:.0f} m away."
    )


def to_recommendation_request(c: Constraints, latitude: float, longitude: float) -> RecommendationRequest:
    return RecommendationRequest(
        latitude=latitude,
        longitude=longitude,
        intent=c.intent,
        budget=c.budget,
        available_time_minutes=c.available_time_minutes,
        food_preference=c.food_preference,
        open_now=c.open_now,
        accessibility_requirements=c.accessibility_requirements,
        weights=CLOSER_WEIGHTS if c.prefer_closer else None,
    )


def handle_message(
    db: Session, request: ChatRequest, extractor: IntentExtractor, store: SessionStore
) -> ChatResponse:
    """Raises LLMUnavailableError if the provider can't be reached (the route maps it to 502)."""
    session_id = request.session_id or uuid.uuid4().hex
    previous = store.get(session_id)

    try:
        extracted = extractor.extract(request.message, previous)
    except InvalidLLMOutputError:
        return ChatResponse(
            session_id=session_id, message=UNCLEAR_REPLY, intent=previous, needs_clarification=True,
            recommendations=[], warnings=[],
        )  # fmt: skip

    if extracted.clarification_question:
        return ChatResponse(
            session_id=session_id, message=extracted.clarification_question, intent=previous,
            needs_clarification=True, recommendations=[], warnings=[],
        )  # fmt: skip

    if extracted.follow_up_action == "reset":
        store.clear(session_id)
        previous = None
    constraints = merge(previous, extracted)
    store.set(session_id, constraints)

    warnings: list[str] = []
    if constraints.transportation in ("driving", "cycling"):
        warnings.append(f"Only walking is supported; distances and times assume walking, not {constraints.transportation}.")
    if constraints.location_reference not in (None, "current_location"):
        warnings.append("Searching from a named place isn't supported yet; results use your current location.")

    if request.location is None:
        return ChatResponse(
            session_id=session_id, message=NO_LOCATION_REPLY, intent=constraints, needs_clarification=False,
            recommendations=[], warnings=warnings,
        )  # fmt: skip

    result = recommendation_service.recommend(
        db, to_recommendation_request(constraints, request.location.latitude, request.location.longitude)
    )
    return ChatResponse(
        session_id=session_id,
        message=_reply(constraints, result.recommendations),
        intent=constraints,
        needs_clarification=False,
        recommendations=result.recommendations,
        warnings=warnings + result.warnings,
    )
