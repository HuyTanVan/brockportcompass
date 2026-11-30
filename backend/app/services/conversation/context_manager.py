"""Session context: how follow-up messages keep, replace, or clear earlier constraints.

Rules (tested in tests/unit/test_context_manager.py):
  1. reset         -> drop everything, then apply this message as a new request.
  2. new_request   -> replace the context entirely; nothing is inherited.
  3. refine        -> start from the previous constraints; fields mentioned now override, fields not
                      mentioned (null) are kept, remove_constraints are cleared.
  4. refine with no previous context            -> treated as new_request.
  5. refine whose intent differs from the context's (and isn't "general") -> treated as new_request,
     so an unrelated request never inherits old constraints.

Storage: in memory, per backend process. Only the merged constraints are kept — no message text and no
coordinates. Sessions expire after SESSION_TTL of inactivity (sliding: every read or write resets the timer),
and the least recently used are evicted beyond MAX_SESSIONS.
"""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable

from app.schemas.chat import Constraints, ExtractedIntent

_DEFAULT_FIELDS = Constraints().model_dump()


def _fresh(extracted: ExtractedIntent) -> Constraints:
    return Constraints(
        intent=extracted.intent,
        budget=extracted.budget,
        available_time_minutes=extracted.available_time_minutes,
        food_preference=extracted.food_preference or [],
        service_type=extracted.service_type,
        transportation=extracted.transportation,
        open_now=extracted.open_now,
        accessibility_requirements=extracted.accessibility_requirements or [],
        location_reference=extracted.location_reference,
        prefer_closer=bool(extracted.prefer_closer),
    )


def merge(previous: Constraints | None, extracted: ExtractedIntent) -> Constraints:
    action = extracted.follow_up_action
    if action != "refine" or previous is None:
        return _fresh(extracted)
    if extracted.intent != previous.intent and extracted.intent != "general":
        return _fresh(extracted)

    data = previous.model_dump()
    for field in extracted.remove_constraints or []:
        data[field] = _DEFAULT_FIELDS[field]
    for field in ("budget", "available_time_minutes", "service_type", "open_now", "location_reference"):
        value = getattr(extracted, field)
        if value is not None:
            data[field] = value
    if extracted.food_preference:  # "only Asian food" replaces earlier preferences
        data["food_preference"] = extracted.food_preference
    if extracted.accessibility_requirements:
        data["accessibility_requirements"] = extracted.accessibility_requirements
    if extracted.transportation != "unknown":
        data["transportation"] = extracted.transportation
    if extracted.prefer_closer is not None:
        data["prefer_closer"] = extracted.prefer_closer
    return Constraints.model_validate(data)


class SessionStore:
    def __init__(
        self, ttl_seconds: float = 60 * 60, max_sessions: int = 1000, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._ttl = ttl_seconds
        self._max = max_sessions
        self._clock = clock
        self._lock = threading.Lock()
        self._items: OrderedDict[str, tuple[float, Constraints]] = OrderedDict()

    def get(self, session_id: str) -> Constraints | None:
        with self._lock:
            item = self._items.get(session_id)
            if item is None:
                return None
            stamp, constraints = item
            now = self._clock()
            if now - stamp > self._ttl:
                del self._items[session_id]
                return None
            # Sliding expiration: any access (including turns that only ask a clarification question)
            # keeps the session alive and marks it most recently used.
            self._items[session_id] = (now, constraints)
            self._items.move_to_end(session_id)
            return constraints

    def set(self, session_id: str, constraints: Constraints) -> None:
        with self._lock:
            self._items[session_id] = (self._clock(), constraints)
            self._items.move_to_end(session_id)
            while len(self._items) > self._max:
                self._items.popitem(last=False)

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._items.pop(session_id, None)

    def __len__(self) -> int:
        return len(self._items)


_store: SessionStore | None = None


def get_session_store() -> SessionStore:
    """FastAPI dependency (process-wide store). Override in tests."""
    global _store
    if _store is None:
        from app.core.config import get_settings

        settings = get_settings()
        _store = SessionStore(settings.session_ttl_minutes * 60, settings.max_sessions)
    return _store
