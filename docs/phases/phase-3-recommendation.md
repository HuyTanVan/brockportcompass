# Phase 3 — Recommendation baseline

**Status:** Done · **Commit:** `feecf8c` (2026-11-13) · **Branch:** `phase-3-recommendation` (from `phase-2-dataset-db`) · **Started:** 2026-11-13

## Goal

Structured requests produce deterministic, explainable rankings from database records.

## What was built

- `schemas/recommendation.py`: `RecommendationRequest` (location, intent, budget, time, food preferences, open now, wheelchair, `strict`, radius, limit, method, weights, `at_time`), `RecommendationResponse` (effective weights, exclusion counts, warnings), `Recommendation` (score, component scores, reason codes, price/opening/accessibility status).
- `services/recommendation/filters.py`: intent → category plus hard constraints (category, time, open now, budget, wheelchair).
- `services/recommendation/opening_hours.py`: small OSM `opening_hours` parser; unsupported syntax counts as unknown.
- `services/recommendation/ranker.py`: distance-only baseline and weighted ranking with reason codes.
- `services/recommendation/service.py`: candidates → filters → ranking, plus warnings.
- `api/routes/recommendations.py`: `POST /api/v1/recommendations`, registered in `main.py`.
- `core/config.py`: `campus_timezone` (default `America/New_York`).
- Full design in [`docs/recommendation.md`](../recommendation.md).

## Key decisions

- **Unknown ≠ true.** Missing hours, price or accessibility data never passes a constraint. It is kept and labelled by default, and excluded with `strict: true`.
- **Time constraint uses a lower bound.** Straight-line walking time can only prove a place is too far. Real route times come in Phase 5.
- **Missing data scores 0.5, not 1.** A requested component with unknown data is "might fit". Components that weren't requested are dropped and the weights renormalized, so the score isn't diluted.
- **Price-level → USD bands are an assumption.** They're documented, and only used when a record has `price_level` (none do yet).
- **Quality is always dropped** because there's no sourced rating data. Nothing is invented.
- **`at_time`** lets tests and evaluation fix the clock, so "open now" results are repeatable.
- Ranking is pure Python on the candidate list: deterministic, with ties broken by distance and then ID.

## How to verify

```bash
docker compose exec backend pytest
curl -X POST localhost:8000/api/v1/recommendations -H 'content-type: application/json' \
  -d '{"latitude":43.2097,"longitude":-77.9519,"food_preference":["pizza"],"budget":12,"open_now":true}'
```

Or use http://localhost:8000/docs → `POST /recommendations`.

## Tests

2026-11-13: **59 passed** (`pytest`, backend), including the 12 from earlier phases.

- `tests/unit/test_opening_hours.py`: day ranges, wrapping ranges, overrides, past-midnight hours, lunch breaks, 24/7; unsupported syntax gives unknown.
- `tests/unit/test_recommendation.py`: each hard constraint (including strict mode), price bands, wheelchair verification, distance baseline, preference matching (synonyms, plurals, amenity, mismatch, unknown), renormalized weights, custom weights, tie-breaking and determinism, limit, validation.
- `tests/integration/test_recommendations_api.py` (synthetic data in `brockportai_test`): baseline order, weighted preference with explanations, open now with a fixed time and strict mode, study/service intents, invalid requests give 422.

Real-data check (19:52 local time, from the campus center, pizza + $12 + open now):
1. Brockway Hall (311 m)
2. Harrison Dining Hall (343 m)
3. Mark's Pizzeria (1146 m)
4. Salvatore's (1466 m)

Java Junction was excluded as closed (it closes at 16:00). Price and hours were unknown for all of them, and the warnings said so.

## Open items / known issues

- **The dining halls outrank the pizza places for "pizza".** Their cuisine is unknown (0.5) and they're much closer. This is expected with the default weights. Don't tune yet: Phase 6 compares the methods against human-labelled judgments first.
- No price data at all, so budget is always "unknown" until records are checked or enriched.
- Only 3 of 17 records have opening hours.
- `available_time_minutes` is total outing time: the filter estimates a round-trip walk only. The walking estimate is straight-line and actual routes take longer; eating, queue, and service time are not estimated.
- No frontend for recommendations yet. That comes with the chat UI in Phase 4.
- Phase 2 items still open: check the data by hand, and look at the map markers.

## Next

Phase 4: LLM intent extraction and conversation. Turn the student's message into a `RecommendationRequest`-shaped intent, validated with Pydantic and mocked in tests.
