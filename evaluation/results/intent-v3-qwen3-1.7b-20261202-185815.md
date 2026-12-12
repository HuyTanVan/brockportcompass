# Intent eval: intent-v3 / qwen3:1.7b

2026-12-02T18:58:15 · 1 cases × 1 run(s)

- **All cases:** 0/1 (0%)
- **Cases the current schema can express:** 0/1 (0%)

| Field | Correct |
| --- | --- |
| accessibility_requirements | 1/1 (100%) |
| available_time_minutes | 1/1 (100%) |
| budget | 1/1 (100%) |
| clarification | 1/1 (100%) |
| follow_up_action | 0/1 (0%) |
| food_preference | 1/1 (100%) |
| intent | 1/1 (100%) |
| location_reference | 1/1 (100%) |
| open_now | 1/1 (100%) |
| prefer_closer | 1/1 (100%) |
| remove_constraints | 0/1 (0%) |
| service_type | 1/1 (100%) |
| transportation | 1/1 (100%) |

| Tag | Passed |
| --- | --- |
| budget | 0/1 (0%) |
| food | 0/1 (0%) |
| time | 0/1 (0%) |

## Failures

| Case | Message | Wrong fields | Got |
| --- | --- | --- | --- |
| food-01 | I'm hungry and have $12, I need to be back in 20 minutes | follow_up_action, remove_constraints | `{"follow_up_action": "refine", "remove_constraints": ["budget"]}` |
