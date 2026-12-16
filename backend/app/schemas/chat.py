"""Pydantic schemas for POST /api/v1/chat, the LLM's structured output, and session constraints."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.recommendation import Intent, Recommendation, RecommendationResponse, ServiceType

Transportation = Literal["walking", "driving", "cycling", "unknown"]
FollowUpAction = Literal["new_request", "refine", "reset"]
ClearableField = Literal[
    "budget", "available_time_minutes", "food_preference", "service_type", "open_now", "accessibility_requirements"
]


class ExtractedIntent(BaseModel):
    """What the LLM must return (OpenAI structured output). Untrusted until validated by this model.

    Every field is required but nullable so the schema works in strict mode: null means
    "not mentioned in this message", never "false" or "any".
    """

    intent: Intent = Field(description="What the student wants. Use 'general' only if no category fits.")
    budget: float | None = Field(description="Maximum spend in US dollars, only if stated.")
    available_time_minutes: int | None = Field(description="Total time the student has, in minutes, only if stated.")
    food_preference: list[str] | None = Field(description="Cuisines or food types asked for, e.g. ['pizza'].")
    service_type: ServiceType | None = Field(description="For find_service: the kind of service, if one fits.")
    transportation: Transportation = Field(description="'unknown' unless the student says how they travel.")
    open_now: bool | None = Field(description="true if the student needs somewhere open now.")
    accessibility_requirements: list[Literal["wheelchair"]] | None
    location_reference: str | None = Field(
        description="'current_location', a named campus place the student wants to search from, or null."
    )
    follow_up_action: FollowUpAction = Field(
        description="'refine' adjusts the previous request; 'new_request' starts over; 'reset' clears everything."
    )
    remove_constraints: list[ClearableField] | None = Field(
        description="Earlier constraints the student explicitly drops, e.g. 'any price is fine' -> ['budget']."
    )
    prefer_closer: bool | None = Field(description="true if the student asks for somewhere closer/nearer.")
    clarification_question: str | None = Field(
        description="A short question to ask when the request is too unclear to search. Otherwise null."
    )


class Constraints(BaseModel):
    """Effective constraints for a session after merging follow-ups. This is what gets searched."""

    intent: Intent = "general"
    budget: float | None = Field(None, ge=0, le=1000)
    available_time_minutes: int | None = Field(None, ge=1, le=600)
    food_preference: list[str] = Field(default_factory=list, max_length=10)
    service_type: ServiceType | None = None
    transportation: Transportation = "unknown"
    open_now: bool | None = None
    accessibility_requirements: list[Literal["wheelchair"]] = Field(default_factory=list)
    location_reference: str | None = None
    prefer_closer: bool = False


class Coordinates(BaseModel):
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{1,100}$")
    location: Coordinates | None = None


class ChatResponse(BaseModel):
    session_id: str
    message: str
    # Effective constraints after this turn; None when the turn asked a clarification question.
    intent: Constraints | None
    needs_clarification: bool
    recommendations: list[Recommendation]
    recommendation_debug: RecommendationResponse | None = None
    route: None = None  # Phase 5
    warnings: list[str]
