"""The intent prompt's food vocabulary must stay in sync with the dataset and the ranker."""

import json
from pathlib import Path

import pytest

from app.services.llm import prompts
from app.services.recommendation.ranker import PREFERENCE_GROUPS, _normalize

DATA = Path(__file__).resolve().parents[3] / "data" / "processed" / "locations_verified.json"


def test_ranker_groups_are_offered_to_the_model() -> None:
    assert set(PREFERENCE_GROUPS) <= set(prompts.FOOD_TERMS)


def test_every_food_term_is_normalized() -> None:
    assert all(_normalize(t) == t for t in prompts.FOOD_TERMS)
    assert not set(prompts.FOOD_TERMS) & prompts.MEAL_TAGS


@pytest.mark.skipif(not DATA.exists(), reason="dataset not mounted")
def test_every_food_tag_in_the_dataset_is_in_the_prompt() -> None:
    tags: set[str] = set()
    for record in json.loads(DATA.read_text(encoding="utf-8")):
        if record["category"] != "food":
            continue
        attributes = record.get("attributes") or {}
        tags |= {_normalize(c) for c in attributes.get("cuisine", [])}
        if attributes.get("amenity"):
            tags.add(_normalize(attributes["amenity"]))
    # tex_mex is reached through "mexican"; food_court is how dining halls are tagged (campus_dining).
    reachable = set(prompts.FOOD_TERMS) | {"tex_mex", "food_court", "coffee_shop", "frozen_custard"}
    missing = tags - reachable - prompts.MEAL_TAGS
    assert not missing, f"add to prompts.FOOD_TERMS (or explain here): {sorted(missing)}"


def test_prompt_lists_the_terms() -> None:
    assert all(t in prompts.INTENT_SYSTEM_PROMPT for t in prompts.FOOD_TERMS)


def test_prompt_extracts_food_preference_alongside_budget_and_time() -> None:
    prompt = " ".join(prompts.INTENT_SYSTEM_PROMPT.split())
    assert (
        '"I want a pizza and have $15, and I only have 20 min before class" means '
        'food_preference=["pizza"], budget=15, available_time_minutes=20.'
    ) in prompt
