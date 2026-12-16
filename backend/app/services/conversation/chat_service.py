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

# (singular, plural)
_INTENT_NOUN = {
    "find_food": ("place to eat", "places to eat"),
    "find_study_space": ("study space", "study spaces"),
    "find_service": ("campus service", "campus services"),
    "find_recreation": ("recreation spot", "recreation spots"),
    "general": ("place", "places"),
}


_SERVICE_NOUN = {
    "bank": ("bank", "banks"),
    "pharmacy": ("pharmacy", "pharmacies"),
    "post_office": ("post office", "post offices"),
    "clinic": ("clinic", "clinics"),
    "grocery": ("grocery store", "grocery stores"),
}


def _describe(c: Constraints) -> str:
    """What the student asked for. Worded as the request, not as a promise the results satisfy it
    (e.g. price data may be unknown); per-result status is in the cards and warnings."""
    parts = []
    if c.food_preference:
        parts.append(" / ".join(p.replace("_", " ") for p in c.food_preference))
    if c.budget is not None:
        parts.append(f"budget ${c.budget:g}")
    if c.available_time_minutes is not None:
        parts.append(f"{c.available_time_minutes} min available")
    if c.open_now:
        parts.append("open now")
    if c.accessibility_requirements:
        parts.append("wheelchair access")
    if c.prefer_closer:
        parts.append("closer")
    return f" You asked for: {', '.join(parts)}." if parts else ""


def _reply(c: Constraints, results: list[Recommendation]) -> str:
    singular, plural = (
        _SERVICE_NOUN[c.service_type] if c.intent == "find_service" and c.service_type else _INTENT_NOUN[c.intent]
    )
    if not results:
        return f"I couldn't find any {plural} for that.{_describe(c)} Try relaxing a constraint."
    top = results[0]
    found = f"I found 1 {singular}" if len(results) == 1 else f"I found {len(results)} {plural}"
    return f"{found}.{_describe(c)} Top pick: {top.name}, about {top.distance_meters:.0f} m away."


def to_recommendation_request(c: Constraints, latitude: float, longitude: float) -> RecommendationRequest:
    return RecommendationRequest(
        latitude=latitude,
        longitude=longitude,
        intent=c.intent,
        budget=c.budget,
        available_time_minutes=c.available_time_minutes,
        food_preference=c.food_preference,
        service_type=c.service_type,
        open_now=c.open_now,
        accessibility_requirements=c.accessibility_requirements,
        weights=CLOSER_WEIGHTS if c.prefer_closer else None,
    )

# this is the main entry point for the chat pipeline; 
# the route handler is just a thin wrapper that handles errors and HTTP details
def handle_message( db: Session, request: ChatRequest, extractor: IntentExtractor, store: SessionStore) -> ChatResponse:
    """Raises LLMUnavailableError if the provider can't be reached (the route maps it to 502)."""
    # 1. Get the session ID and previous constraints (if any)
    session_id = request.session_id or uuid.uuid4().hex
    previous = store.get(session_id)

    try:
        # 2. Extract the intent and constraints from the message using the LLM
        extracted = extractor.extract(request.message, previous)
    except InvalidLLMOutputError:
        return ChatResponse(
            session_id=session_id, message=UNCLEAR_REPLY, intent=previous, needs_clarification=True,
            recommendations=[], warnings=[],
        )  # fmt: skip

    # 3. If the LLM asks for clarification, return that to the user without changing the session state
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

    # current/picked location is required for recommendations
    if request.location is None:
        return ChatResponse(
            session_id=session_id, message=NO_LOCATION_REPLY, intent=constraints, needs_clarification=False,
            recommendations=[], warnings=warnings,
        )  # fmt: skip

    # 4. Get recommendations from the deterministic service, and return them with a templated reply
    result = recommendation_service.recommend(
        db, to_recommendation_request(constraints, request.location.latitude, request.location.longitude)
    )
    return ChatResponse(
        session_id=session_id,
        message=_reply(constraints, result.recommendations),
        intent=constraints,
        needs_clarification=False,
        recommendations=result.recommendations,
        recommendation_debug=result,
        warnings=warnings + result.warnings,
    )
