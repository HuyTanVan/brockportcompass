# Intent extraction evaluation

`cases.jsonl` holds labeled chat messages. `backend/scripts/eval_intent.py` sends each one to the real
extractor and checks the result.

```bash
# Docker
docker compose exec backend python -m scripts.eval_intent --runs 3
# local venv (from backend/)
python -m scripts.eval_intent --runs 3
python -m scripts.eval_intent --only food-05 follow-03 --no-save
```

It needs `OPENAI_API_KEY` and `OPENAI_MODEL`. One run of all cases on gpt-4o-mini costs well under a cent.
Results are saved to `evaluation/results/<prompt version>-<model>-<time>.json` (every prediction)
and a `.md` summary next to it.

## Case format

One JSON object per line:

```json
{"id": "follow-03", "tags": ["follow_up", "remove"],
 "previous": {"intent": "find_food", "budget": 12},
 "message": "any price is fine",
 "expected": {"intent": "find_food", "follow_up_action": "refine", "remove_constraints": ["budget"]}}
```

- `previous` (optional) is the session's constraints before this message (a `Constraints` object).
- `expected` lists only what the message says. **Every field it leaves out must come back empty**
  (`follow_up_action` defaults to `new_request`), so guessing is wrong. `"*"` means "don't check".
- `clarification: true` means the model should ask a question instead of searching.

## Scoring rules

| Field | Passes when |
| --- | --- |
| `food_preference` | The predicted words reach the **same dataset tags** as the expected ones, using the ranker's synonym groups. So `coffee` and `coffee_shop` are both fine, but `tacos` fails because nothing in the data is tagged `taco`. Words with no tag in the data at all (e.g. `sushi`) are compared as words. |
| `open_now`, `prefer_closer` | null and false count as the same. |
| lists | Compared as sets. |
| `location_reference` | Either string contains the other; null and `current_location` count as the same. |
| Follow-ups | Repeating a value from `previous` counts as "not mentioned", since it gives the same result after the merge. |
| Fields or intents the schema doesn't have yet | Always fail, and are reported as unsupported. Examples are `service_type` and `find_recreation`. The summary gives the overall score and the score on the cases the current schema can express. |

When the prompt changes, bump `PROMPT_VERSION` in `backend/app/services/llm/prompts.py` and rerun.
