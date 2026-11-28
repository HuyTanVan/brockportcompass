"""Scoring rules of scripts/eval_intent.py — no API calls."""

import json
from pathlib import Path

from app.schemas.chat import ExtractedIntent
from scripts.eval_intent import load_cases, load_vocabulary, preference_matches, score_case

VOCAB = {"pizza", "subs", "sandwich", "coffee_shop", "cafe", "mexican", "tex_mex", "burger", "fast_food"}

EMPTY = {
    "intent": "find_food", "budget": None, "available_time_minutes": None, "food_preference": None, "service_type": None,
    "transportation": "unknown", "open_now": None, "accessibility_requirements": None, "location_reference": None,
    "follow_up_action": "new_request", "remove_constraints": None, "prefer_closer": None,
    "clarification_question": None,
}  # fmt: skip


def intent(**fields: object) -> ExtractedIntent:
    return ExtractedIntent(**{**EMPTY, **fields})


def test_preference_scored_by_dataset_match_not_exact_word() -> None:
    assert preference_matches(["coffee"], ["coffee"], VOCAB)
    assert preference_matches(["coffee_shop"], ["coffee"], VOCAB)  # same places
    assert preference_matches(["subs"], ["subs", "sandwich"], VOCAB)  # subset that hits is fine
    assert not preference_matches(["tacos"], ["mexican"], VOCAB)  # "taco" matches nothing in the data
    assert not preference_matches(["pizza", "tacos"], ["pizza"], VOCAB)  # extra useless term
    assert not preference_matches(["burger"], ["pizza"], VOCAB)
    assert preference_matches(["Sushi"], ["sushi"], VOCAB)  # not in the data: compare words
    assert preference_matches(None, None, VOCAB) and preference_matches([], None, VOCAB)
    assert not preference_matches(["pizza"], None, VOCAB)  # guessed a preference


def test_unlisted_fields_must_be_empty() -> None:
    case = {"expected": {"intent": "find_food", "budget": 12}}
    assert score_case(case, intent(budget=12.0), VOCAB)["passed"]
    guessed = score_case(case, intent(budget=12.0, open_now=True), VOCAB)
    assert not guessed["passed"] and guessed["fields"]["open_now"] is False


def test_star_skips_a_field_and_null_equals_false_for_flags() -> None:
    case = {"expected": {"intent": "*", "clarification": True}}
    assert score_case(case, intent(intent="general", clarification_question="What do you need?"), VOCAB)["passed"]
    assert score_case({"expected": {"intent": "find_food"}}, intent(prefer_closer=False), VOCAB)["passed"]


def test_location_reference_allows_containment() -> None:
    case = {"expected": {"intent": "find_food", "location_reference": "library"}}
    assert score_case(case, intent(location_reference="Drake Memorial Library"), VOCAB)["passed"]
    assert score_case({"expected": {"intent": "find_food"}}, intent(location_reference="current_location"), VOCAB)[
        "passed"
    ]


def test_unsupported_field_and_intent_fail_and_are_reported() -> None:
    scored = score_case({"expected": {"intent": "find_food", "dish": "pho"}}, intent(), VOCAB)
    assert not scored["passed"] and scored["unsupported"] == ["dish"]
    scored = score_case({"expected": {"intent": "find_parking"}}, intent(intent="general"), VOCAB)
    assert scored["unsupported"] == ["intent=find_parking"]


def test_service_type_is_checked_and_defaults_to_empty() -> None:
    case = {"expected": {"intent": "find_service", "service_type": "pharmacy"}}
    assert score_case(case, intent(intent="find_service", service_type="pharmacy"), VOCAB)["passed"]
    assert not score_case(case, intent(intent="find_service", service_type="clinic"), VOCAB)["passed"]
    assert not score_case({"expected": {"intent": "find_service"}}, intent(intent="find_service", service_type="bank"), VOCAB)[
        "passed"
    ]


def test_cases_file_comments_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / "cases.jsonl"
    path.write_text('/*\nheader\n{"not": "a case"}\n*/\n// section\n\n{"id": "a"}\n  // indented\n{"id": "b"}\n')
    assert [c["id"] for c in load_cases(path)] == ["a", "b"]


def test_repeating_previous_value_in_follow_up_is_not_a_guess() -> None:
    case = {"previous": {"intent": "find_food", "budget": 12}, "expected": {"intent": "find_food", "follow_up_action": "refine"}}
    assert score_case(case, intent(follow_up_action="refine", budget=12.0), VOCAB)["passed"]
    assert not score_case(case, intent(follow_up_action="refine", budget=9.0), VOCAB)["passed"]


def test_extraction_error_fails_the_case() -> None:
    assert not score_case({"expected": {"intent": "find_food"}}, None, VOCAB)["passed"]


def test_vocabulary_from_dataset(tmp_path: Path) -> None:
    path = tmp_path / "locations.json"
    path.write_text(json.dumps([
        {"attributes": {"cuisine": ["Tex-Mex", "mexican"], "amenity": "fast_food"}},
        {"attributes": {}},
    ]))  # fmt: skip
    assert load_vocabulary(path) == {"tex_mex", "mexican", "fast_food"}


def test_committed_cases_are_well_formed() -> None:
    cases_path = Path(__file__).resolve().parents[3] / "evaluation" / "intent" / "cases.jsonl"
    if not cases_path.exists():  # not mounted in the container
        return
    cases = load_cases(cases_path)
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    for case in cases:
        assert case["message"] and "intent" in case["expected"]
