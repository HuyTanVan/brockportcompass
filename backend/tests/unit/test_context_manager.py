"""Follow-up context rules and the session store."""

from typing import Any

from app.schemas.chat import Constraints, ExtractedIntent
from app.services.conversation.context_manager import SessionStore, merge


def extracted(**fields: Any) -> ExtractedIntent:
    base: dict[str, Any] = {
        "intent": "find_food",
        "budget": None,
        "available_time_minutes": None,
        "food_preference": None,
        "service_type": None,
        "transportation": "unknown",
        "open_now": None,
        "accessibility_requirements": None,
        "location_reference": None,
        "follow_up_action": "new_request",
        "remove_constraints": None,
        "prefer_closer": None,
        "clarification_question": None,
    }
    return ExtractedIntent(**{**base, **fields})


def test_readme_three_turn_example() -> None:
    # 1. "Find food under $12."  2. "Only Asian food."  3. "Closer to me."
    c1 = merge(None, extracted(budget=12))
    assert (c1.budget, c1.food_preference, c1.prefer_closer) == (12, [], False)

    c2 = merge(c1, extracted(follow_up_action="refine", food_preference=["asian"]))
    assert (c2.budget, c2.food_preference) == (12, ["asian"])

    c3 = merge(c2, extracted(follow_up_action="refine", prefer_closer=True))
    assert (c3.budget, c3.food_preference, c3.prefer_closer) == (12, ["asian"], True)


def test_new_request_inherits_nothing() -> None:
    previous = Constraints(budget=12, food_preference=["asian"], open_now=True, prefer_closer=True)
    result = merge(previous, extracted(food_preference=["pizza"]))
    assert result == Constraints(intent="find_food", food_preference=["pizza"])


def test_refine_with_different_intent_is_treated_as_new() -> None:
    previous = Constraints(intent="find_food", budget=12, food_preference=["asian"])
    result = merge(previous, extracted(intent="find_study_space", follow_up_action="refine"))
    assert result == Constraints(intent="find_study_space")


def test_refine_with_general_intent_keeps_context() -> None:
    previous = Constraints(intent="find_food", budget=12)
    result = merge(previous, extracted(intent="general", follow_up_action="refine", open_now=True))
    assert (result.intent, result.budget, result.open_now) == ("find_food", 12, True)


def test_refine_without_context_is_new() -> None:
    assert merge(None, extracted(follow_up_action="refine", budget=8)) == Constraints(intent="find_food", budget=8)


def test_refine_overrides_and_removes() -> None:
    previous = Constraints(intent="find_food", budget=12, food_preference=["asian"], available_time_minutes=20)
    result = merge(
        previous,
        extracted(follow_up_action="refine", budget=8, remove_constraints=["food_preference"]),
    )
    assert (result.budget, result.food_preference, result.available_time_minutes) == (8, [], 20)


def test_service_type_is_kept_on_refine_and_can_be_removed() -> None:
    first = merge(None, extracted(intent="find_service", service_type="pharmacy"))
    assert first.service_type == "pharmacy"
    closer = merge(first, extracted(intent="find_service", follow_up_action="refine", prefer_closer=True))
    assert closer.service_type == "pharmacy" and closer.prefer_closer
    cleared = merge(closer, extracted(intent="find_service", follow_up_action="refine", remove_constraints=["service_type"]))
    assert cleared.service_type is None


def test_refine_keeps_transportation_unless_stated() -> None:
    previous = Constraints(intent="find_food", transportation="cycling")
    assert merge(previous, extracted(follow_up_action="refine")).transportation == "cycling"
    assert merge(previous, extracted(follow_up_action="refine", transportation="walking")).transportation == "walking"


def test_reset_starts_over() -> None:
    previous = Constraints(budget=12, food_preference=["asian"])
    assert merge(previous, extracted(follow_up_action="reset")) == Constraints(intent="find_food")


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_session_store_expiry_and_eviction() -> None:
    clock = FakeClock()
    store = SessionStore(ttl_seconds=60, max_sessions=2, clock=clock)
    store.set("a", Constraints(budget=1))
    clock.now = 59
    assert store.get("a") == Constraints(budget=1)
    clock.now = 121  # 62 s after the last access
    assert store.get("a") is None

    store.set("x", Constraints())
    store.set("y", Constraints())
    store.set("z", Constraints())  # evicts the oldest
    assert store.get("x") is None and store.get("y") is not None and len(store) == 2

    store.clear("y")
    assert store.get("y") is None


def test_session_store_sliding_expiration() -> None:
    clock = FakeClock()
    store = SessionStore(ttl_seconds=3600, clock=clock)
    store.set("s", Constraints(budget=5))
    for minute in (50, 100, 150):  # read every 50 min: never idle for an hour
        clock.now = minute * 60
        assert store.get("s") == Constraints(budget=5)
    clock.now = 150 * 60 + 3601  # idle just over an hour
    assert store.get("s") is None


def test_session_store_read_counts_as_recent_use_for_eviction() -> None:
    clock = FakeClock()
    store = SessionStore(max_sessions=2, clock=clock)
    store.set("old", Constraints())
    store.set("new", Constraints())
    store.get("old")  # now the most recently used
    store.set("third", Constraints())
    assert store.get("new") is None and store.get("old") is not None


def test_default_ttl_is_one_hour() -> None:
    from app.core.config import Settings

    assert Settings(_env_file=None).session_ttl_minutes == 60
