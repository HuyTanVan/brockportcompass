"""Hard-constraint filters and ranking. All candidates are SYNTHETIC test fixtures, not real destinations."""

import uuid
from datetime import datetime
from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas.location import NearbyLocationOut
from app.schemas.recommendation import RecommendationRequest, Weights
from app.services.recommendation.filters import apply_hard_constraints, evaluate, price_status
from app.services.recommendation.menu_signals import MenuOfferingSignal
from app.services.recommendation.ranker import preference_match, rank

MON_NOON = datetime(2026, 11, 16, 12, 0)


def cand(name: str, distance: float, *, category: str = "food", verified: bool = False, **fields: Any) -> NearbyLocationOut:
    return NearbyLocationOut(
        id=uuid.uuid5(uuid.NAMESPACE_URL, f"test:{name}"),
        name=name,
        category=category,
        description=None,
        latitude=0.0,
        longitude=0.0,
        price_level=fields.get("price_level"),
        opening_hours=fields.get("opening_hours"),
        attributes=fields.get("attributes", {}),
        source_name="synthetic-test-fixture",
        source_url=None,
        verified_at=datetime(2026, 11, 1) if verified else None,
        verified=verified,
        distance_meters=distance,
    )


def req(**fields: Any) -> RecommendationRequest:
    return RecommendationRequest(latitude=0.0, longitude=0.0, **fields)


def run(candidates: list[NearbyLocationOut], request: RecommendationRequest, category: str | None = "food"):
    kept, excluded = apply_hard_constraints(candidates, request, category, MON_NOON)
    results, weights = rank(kept, request, request.method)
    return results, weights, excluded


# --- hard constraints -------------------------------------------------------------------------


def test_category_mismatch_is_excluded() -> None:
    results, _, excluded = run([cand("Food", 100), cand("Lib", 50, category="library")], req())
    assert [r.name for r in results] == ["Food"]
    assert excluded == {"category_mismatch": 1}


def test_general_intent_keeps_all_categories() -> None:
    results, _, _ = run([cand("Food", 100), cand("Lib", 50, category="library")], req(intent="general"), None)
    assert {r.name for r in results} == {"Food", "Lib"}


def test_general_intent_skips_residences_and_plain_buildings() -> None:
    candidates = [cand("Food", 100), cand("Dorm", 10, category="residence"), cand("Hall", 20, category="campus_building")]
    results, _, excluded = run(candidates, req(intent="general"), None)
    assert [r.name for r in results] == ["Food"]
    assert excluded == {"category_mismatch": 2}


def test_study_spaces_include_places_marked_as_study_spaces() -> None:
    candidates = [
        cand("Lib", 50, category="library"),
        cand("Union", 60, category="campus_building", attributes={"study_space": "yes"}),
        cand("Dorm lounge", 10, category="residence", attributes={"study_space": "residents"}),
        cand("Food", 5),
    ]
    results, _, _ = run(candidates, req(intent="find_study_space"), "library")
    assert {r.name for r in results} == {"Lib", "Union"}


def test_service_type_keeps_only_matching_kinds() -> None:
    candidates = [
        cand("CVS", 300, category="service", attributes={"kind": "chemist"}),
        cand("Post office", 100, category="service", attributes={"kind": "post_office"}),
        cand("Bank", 50, category="service", attributes={"kind": "bank"}),
    ]
    results, _, excluded = run(candidates, req(intent="find_service", service_type="pharmacy"), "service")
    assert [r.name for r in results] == ["CVS"]
    assert excluded == {"service_type_mismatch": 2}
    results, _, _ = run(candidates, req(intent="find_service"), "service")  # no type: all services
    assert len(results) == 3


def test_service_type_ignored_outside_find_service() -> None:
    results, _, _ = run([cand("Food", 100)], req(intent="find_food", service_type="bank"))
    assert [r.name for r in results] == ["Food"]


def test_recreation_intent_maps_to_recreation_category() -> None:
    from app.services.recommendation.filters import category_for

    assert category_for("find_recreation") == "recreation"


def test_available_time_accounts_for_round_trip() -> None:
    # 300 m is under 10 minutes round-trip at 84 m/min; 500 m is over.
    results, _, excluded = run(
        [cand("Near", 300, category="service"), cand("Far", 500, category="service")],
        req(intent="find_service", available_time_minutes=10),
        "service",
    )
    assert [r.name for r in results] == ["Near"]
    assert excluded == {"beyond_available_time": 1}
    assert "reachable_in_time" in results[0].reasons


def test_food_time_accounts_for_round_trip_without_assuming_meal_duration() -> None:
    results, _, excluded = run(
        [cand("Nearby", 600), cand("Far", 900)],
        req(available_time_minutes=15),
    )
    assert [r.name for r in results] == ["Nearby"]
    assert "reachable_in_time" in results[0].reasons
    assert excluded == {"beyond_available_time": 1}


def test_open_now_excludes_closed_and_keeps_unknown_unless_strict() -> None:
    open_ = cand("Open", 300, opening_hours={"format": "osm", "raw": "Mo-Fr 08:00-17:00"})
    closed = cand("Closed", 100, opening_hours={"format": "osm", "raw": "Sa,Su 08:00-17:00"})
    unknown = cand("Unknown", 200)

    results, _, excluded = run([open_, closed, unknown], req(open_now=True))
    assert {r.name for r in results} == {"Open", "Unknown"}
    assert excluded == {"closed": 1}
    by_name = {r.name: r for r in results}
    assert by_name["Open"].opening_status == "open" and "open_now" in by_name["Open"].reasons
    assert by_name["Unknown"].opening_status == "unknown" and "hours_unknown" in by_name["Unknown"].reasons

    results, _, excluded = run([open_, closed, unknown], req(open_now=True, strict=True))
    assert [r.name for r in results] == ["Open"]
    assert excluded == {"closed": 1, "hours_unknown": 1}


@pytest.mark.parametrize(
    ("price_level", "budget", "expected"),
    [(None, 12, "unknown"), (1, 12, "within_budget"), (2, 12, "unknown"), (3, 12, "over_budget"), (1, None, "not_requested")],
)
def test_price_status(price_level: int | None, budget: float | None, expected: str) -> None:
    assert price_status(cand("X", 100, price_level=price_level), budget) == expected


def test_menu_prices_override_static_price_and_partial_prices_stay_unknown() -> None:
    candidate = cand("Hall", 100, attributes={"typical_meal_usd": 25})
    priced = (MenuOfferingSignal("Cheese Pizza", None, None, 12.0),)
    assert price_status(candidate, 15, priced) == "within_budget"
    assert price_status(candidate, 10, priced) == "over_budget"

    partially_priced = (
        MenuOfferingSignal("Cheese Pizza", None, None, 20.0),
        MenuOfferingSignal("Salad", None, None, None),
    )
    assert price_status(candidate, 15, partially_priced) == "unknown"


def test_current_menu_item_can_match_a_food_preference() -> None:
    candidate = cand("Dining Hall", 100, attributes={"amenity": "food_court"})
    evaluation = evaluate(
        candidate,
        req(food_preference=["pizza"]),
        "food",
        MON_NOON,
        (MenuOfferingSignal("Cheese Pizza", "Entree", None, 12.0),),
    )
    assert preference_match(evaluation, ["pizza"]) == (1.0, "preference_match")


def test_budget_excludes_over_and_labels_unknown() -> None:
    cheap, pricey, unknown = cand("Cheap", 400, price_level=1), cand("Pricey", 100, price_level=3), cand("Unknown", 200)
    results, _, excluded = run([cheap, pricey, unknown], req(budget=12))
    assert excluded == {"over_budget": 1}
    by_name = {r.name: r for r in results}
    assert by_name["Cheap"].components.budget == 1.0
    assert by_name["Unknown"].components.budget == 0.5  # unknown is not a perfect score
    assert "price_unknown" in by_name["Unknown"].reasons

    _, _, excluded = run([cheap, pricey, unknown], req(budget=12, strict=True))
    assert excluded == {"over_budget": 1, "price_unknown": 1}


def test_wheelchair_requires_verified_yes() -> None:
    verified_yes = cand("VerifiedYes", 100, verified=True, attributes={"wheelchair": "yes"})
    unverified_yes = cand("UnverifiedYes", 100, attributes={"wheelchair": "yes"})
    no = cand("No", 100, attributes={"wheelchair": "no"})
    missing = cand("Missing", 100)
    request = req(accessibility_requirements=["wheelchair"])

    statuses = {c.name: evaluate(c, request, "food", MON_NOON).accessibility for c in (verified_yes, unverified_yes, no, missing)}
    assert statuses == {"VerifiedYes": "met", "UnverifiedYes": "unverified", "No": "not_met", "Missing": "unknown"}

    _, _, excluded = run([verified_yes, unverified_yes, no, missing], req(accessibility_requirements=["wheelchair"], strict=True))
    assert excluded == {"accessibility_not_met": 1, "accessibility_unverified": 2}


# --- ranking ----------------------------------------------------------------------------------


def test_distance_baseline_orders_by_distance() -> None:
    candidates = [cand("C", 900), cand("A", 100), cand("B", 500)]
    results, weights, _ = run(candidates, req(method="distance", food_preference=["pizza"]))
    assert [r.name for r in results] == ["A", "B", "C"]
    assert weights == {"distance": 1.0}
    assert results[0].score == pytest.approx(1 - 100 / 2000)


def test_weighted_ranking_uses_preference() -> None:
    pizza = cand("Pizza", 800, attributes={"amenity": "restaurant", "cuisine": ["pizza"]})
    burger = cand("Burger", 100, attributes={"amenity": "fast_food", "cuisine": ["burger"]})
    results, weights, _ = run([pizza, burger], req(food_preference=["pizza"]))
    assert [r.name for r in results] == ["Pizza", "Burger"]
    # budget and quality not used -> distance 0.4 and preference 0.3 renormalized
    assert weights == pytest.approx({"distance": 0.4 / 0.7, "preference": 0.3 / 0.7}, abs=1e-5)
    assert results[0].components.preference == 1.0 and "preference_match" in results[0].reasons
    assert results[1].components.preference == 0.0 and "preference_mismatch" in results[1].reasons


@pytest.mark.parametrize(
    ("preference", "attributes", "expected"),
    [
        ("Asian", {"amenity": "restaurant", "cuisine": ["thai"]}, 1.0),  # group synonym
        ("burgers", {"amenity": "fast_food", "cuisine": ["burger"]}, 1.0),  # plural
        ("coffee", {"amenity": "cafe"}, 1.0),  # matches the amenity type
        ("Tex-Mex", {"amenity": "fast_food", "cuisine": ["tex-mex"]}, 1.0),
        ("burger", {"amenity": "fast_food", "cuisine": ["tex-mex"]}, 0.0),  # fast food is not burger
        ("pizza", {"amenity": "food_court"}, 0.5),  # cuisine unknown
    ],
)
def test_preference_matching(preference: str, attributes: dict, expected: float) -> None:
    results, _, _ = run([cand("X", 100, attributes=attributes)], req(food_preference=[preference]))
    assert results[0].components.preference == expected


def test_ties_break_on_distance_and_results_are_deterministic() -> None:
    candidates = [cand(f"Same{i}", 300 + i) for i in range(5)]
    first, _, _ = run(candidates, req(method="weighted"))
    second, _, _ = run(list(reversed(candidates)), req(method="weighted"))
    assert [r.name for r in first] == [r.name for r in second] == ["Same0", "Same1", "Same2", "Same3", "Same4"]


def test_limit_and_unverified_reason() -> None:
    results, _, _ = run([cand(str(i), 100 * i) for i in range(1, 10)], req(limit=3))
    assert len(results) == 3
    assert all("unverified_record" in r.reasons for r in results)


def test_custom_weights_applied() -> None:
    near = cand("Near", 100, attributes={"cuisine": ["burger"]})
    far = cand("Far", 1500, attributes={"cuisine": ["pizza"]})
    weights = Weights(distance=1.0, budget=0.0, preference=0.0, quality=0.0)
    results, applied, _ = run([far, near], req(food_preference=["pizza"], weights=weights))
    assert [r.name for r in results] == ["Near", "Far"]
    assert applied == {"distance": 1.0, "preference": 0.0}


def test_weights_must_sum_to_one() -> None:
    with pytest.raises(ValidationError):
        Weights(distance=0.5, budget=0.5, preference=0.5, quality=0.0)


def test_request_validation() -> None:
    with pytest.raises(ValidationError):
        req(budget=-1)
    with pytest.raises(ValidationError):
        RecommendationRequest(latitude=91, longitude=0)
    with pytest.raises(ValidationError):
        req(accessibility_requirements=["teleporter"])
    assert req(food_preference=["  pizza ", ""]).food_preference == ["pizza"]


def test_typical_meal_price_decides_budget_fit() -> None:
    meal = {"attributes": {"typical_meal_usd": 9.99}}
    results, _, excluded = run([cand("Hall", 100, **meal)], req(budget=12))
    assert results[0].price_status == "within_budget"
    _, _, excluded = run([cand("Hall", 100, **meal)], req(budget=8))
    assert excluded == {"over_budget": 1}
