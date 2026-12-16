# Recommendation baseline

`POST /api/v1/recommendations` takes structured constraints and returns a deterministic, explainable
ranking. Code: `backend/app/services/recommendation/` (`filters.py`, `ranker.py`, `opening_hours.py`, `service.py`).

## Pipeline

1. **Candidates**: PostGIS nearby search (`radius_meters`, default 2000 m; at most 100), limited to the intent's category.
2. **Hard constraints** (`filters.py`), applied before scoring.
3. **Ranking** (`ranker.py`): `method: "distance"` (baseline) or `"weighted"` (default).

## Intent → category

| Intent | Category | Note |
| --- | --- | --- |
| `find_food` | `food` | |
| `find_study_space` | `library` | only libraries exist in the dataset |
| `find_service` | `service` | no records yet, so the result is empty with a warning |
| `general` | any | |

## Hard constraints

Unknown data is never treated as passing. With `strict: false` (default) unknowns are kept and labelled;
with `strict: true` they are excluded. Counts per reason are returned in `excluded`.

| Constraint | Excluded when | Unknown when |
| --- | --- | --- |
| Category | category differs | — |
| `available_time_minutes` | estimated round-trip straight-line walk (84 m/min), plus 10 minutes to eat for `find_food`, exceeds available time | — (straight-line distance is a lower bound, so a candidate that passes may still take too long on actual routes) |
| `open_now: true` | parsed hours say closed | hours missing or unparseable |
| `budget` | price level's lowest typical spend > budget | no `price_level`, or budget falls inside the band |
| `accessibility_requirements: ["wheelchair"]` | OSM `wheelchair=no` | tag missing, or `yes` on an unverified record |

**Assumption:** price level → typical USD spend per person: 1 = $0–10, 2 = $10–25, 3 = $25–50, 4 = $50+
(`PRICE_LEVEL_USD`). It only applies to records that carry a `price_level`; none do yet.

Opening hours are evaluated in campus local time (`CAMPUS_TIMEZONE`, default `America/New_York`). The parser
supports a subset of the OSM syntax (see `opening_hours.py`); anything else counts as unknown.
Available time is the total outing time. The time filter counts the estimated walk both ways and reserves
10 minutes for eating on food searches; it does not estimate queue or service time.

## Weighted score

```text
score = Σ w_i · component_i   over the components used for this request (weights renormalized to sum to 1)
```

| Component | Default weight | Value |
| --- | --- | --- |
| distance | 0.4 | `1 − distance / radius`, clipped to [0, 1] |
| budget | 0.2 | 1 = within budget, 0.5 = unknown; dropped if no budget was given |
| preference | 0.3 | 1 = cuisine/type matches, 0 = known and different, 0.5 = cuisine unknown; dropped if no preference |
| quality | 0.1 | no sourced quality signal yet, so always dropped |

- Weights can be overridden per request (`weights`); they must be non-negative and sum to 1.
- The weights actually applied are returned as `effective_weights`.
- 0.5 for unknown (`UNKNOWN_SCORE`) means "might or might not fit". It is never a perfect score.
- Preference matching is case-insensitive against OSM `cuisine` and `amenity`, with simple plurals and a few
  groups (`asian`, `coffee`, `mexican`, `dessert`; see `PREFERENCE_GROUPS`).
- Ties break on distance, then location ID, so results are deterministic.

## Reason codes

`nearby` (≤ 400 m), `reachable_in_time` (estimated outing fits), `preference_match` / `preference_mismatch` / `preference_unknown`,
`within_budget` / `price_unknown`, `open_now` / `hours_unknown`, `accessibility_met` /
`accessibility_unverified` / `accessibility_unknown`, `unverified_record`.

## Example

```bash
curl -X POST localhost:8000/api/v1/recommendations -H 'content-type: application/json' \
  -d '{"latitude":43.2097,"longitude":-77.9519,"food_preference":["pizza"],"budget":12,"open_now":true}'
```
