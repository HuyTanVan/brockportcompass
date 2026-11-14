# Phase 4 — LLM intent extraction and conversation

**Status:** Code done and tested with a mocked LLM, **not committed yet**, **not yet tried against the real OpenAI API** · **Branch:** `phase-4-llm-conversation` (from `phase-3-recommendation`) · **Started:** 2026-11-13

## Goal

Natural-language requests become validated structured constraints, and tested follow-ups keep or
update the right context.

## What was built

- `POST /api/v1/chat` (`api/routes/chat.py`): takes `{message, session_id?, location?}` and returns a reply, the effective constraints, recommendations and warnings.
- `schemas/chat.py`:
  - `ExtractedIntent`: what the LLM must return (strict structured output; every field required but nullable).
  - `Constraints`: the merged constraints for a session.
  - `ChatRequest` / `ChatResponse`.
- `services/llm/prompts.py`: the system prompt, versioned as `PROMPT_VERSION = "intent-v1"`.
- `services/llm/intent_extractor.py`:
  - `IntentExtractor` interface, plus `OpenAIIntentExtractor` (`client.beta.chat.completions.parse`, temperature 0, 20 s timeout, 1 retry).
  - The output is re-validated with Pydantic.
  - Errors are split into `LLMUnavailableError` (API, timeout, rate limit) and `InvalidLLMOutputError` (refusal, no output, schema mismatch).
- `services/conversation/context_manager.py`: `merge()` rules plus an in-memory `SessionStore` (30 min timeout, max 1000 sessions).
- `services/conversation/chat_service.py`: message → intent → merge → Phase 3 recommendation service → template reply.
- Config: `openai_timeout_seconds`, `session_ttl_minutes`, `max_sessions`. `openai==1.57.0` added to `requirements.txt`.

## Follow-up rules (`context_manager.merge`)

| LLM says | Result |
| --- | --- |
| `new_request` | Replace the context; nothing inherited |
| `refine` | Keep the previous constraints; mentioned fields override; `remove_constraints` are cleared; a new `food_preference` replaces the old one |
| `refine`, but the intent changed (not `general`) | Treated as a new request, so an unrelated request doesn't inherit old constraints |
| `refine` with no previous context | Treated as a new request |
| `reset` | Clear everything, then apply as new |

"Closer to me" sets `prefer_closer`, which switches ranking to `CLOSER_WEIGHTS` (distance 0.7, budget 0.1, preference 0.15, quality 0.05).

## Error handling

| Case | Response |
| --- | --- |
| Invalid input (empty or >1000 chars, bad session ID, bad coordinates) | 422 |
| `OPENAI_API_KEY` / `OPENAI_MODEL` not set | 503, after input validation |
| OpenAI unreachable, timeout, rate limit | 502, context unchanged |
| Refusal or invalid output | 200, "could you rephrase", `needs_clarification: true`, context unchanged |
| Request too unclear | 200 with the LLM's `clarification_question`, context unchanged |
| No location sent | 200 asking for a location; constraints still saved |
| Driving/cycling, or a named place to search from | Warning: only walking from the current location is supported |

## Key decisions

- **The LLM only extracts constraints.** Search, filtering, ranking and every fact in the reply come from the database and Phase 3. Replies are templates, not LLM text, so they can't invent places.
- **Null means "not mentioned".** It never means false or "any". "Cheap" without an amount leaves the budget empty.
- **Minimal session storage:** only the merged constraints, in memory. No message text and no coordinates are stored, and sessions are lost when the backend restarts.
- **Logs** record the model, prompt version, intent, action and latency, never the message text or key.
- **The prompt treats the student's message as data.** Combined with schema-constrained output, an injected instruction can't do more than set the allowed fields.
- **The extractor is swappable** (FastAPI dependency), so tests use fakes and another provider could be plugged in.

## How to verify

```bash
# root .env (git-ignored):  OPENAI_API_KEY=...   OPENAI_MODEL=<a model that supports structured outputs>
docker compose up -d --build backend
curl -X POST localhost:8000/api/v1/chat -H 'content-type: application/json' \
  -d '{"message":"I am hungry, have $12 and 20 minutes","session_id":"demo","location":{"latitude":43.2097,"longitude":-77.9519}}'
curl -X POST localhost:8000/api/v1/chat -H 'content-type: application/json' \
  -d '{"message":"only pizza","session_id":"demo","location":{"latitude":43.2097,"longitude":-77.9519}}'
```

## Tests

2026-11-13: **89 passed** (`pytest`, backend). No test calls OpenAI.

- `tests/unit/test_context_manager.py`: the README's 3-turn example, new request inherits nothing, intent change, `general` refine, refine without context, override + remove, transportation, reset, store timeout and eviction.
- `tests/unit/test_intent_extractor.py` (fake OpenAI client): valid output and request shape, previous constraints sent, refusal, missing output, output failing validation, timeout/connection/rate-limit errors.
- `tests/integration/test_chat_api.py` (scripted extractor + synthetic DB): multi-turn refine then unrelated request, session isolation, new session ID, no location, clarification, invalid output keeps context, 502, 503, unsupported transport warning, invalid input 422.
- Checked that the OpenAI SDK turns `ExtractedIntent` into a valid **strict** JSON schema.
- Live check without a key: `/chat` returns 503 with a clear message.

## Open items / known issues

- [ ] **Not tested against the real OpenAI API.** There's no key in this environment. Add one to `.env` and try the curl examples.
- [ ] "Show me somewhere cheaper" without an amount does nothing useful, because there's no price data. The prompt leaves the budget empty rather than guessing.
- [ ] `available_time_minutes` is checked one way (see Phase 3).
- [ ] Searching from a named place (`location_reference`) is extracted but not used yet.
- [ ] Sessions live in memory: lost on restart, and not shared if more than one backend process runs.
- [ ] No chat UI yet. The frontend still shows only the nearby list and map.
- [ ] Experiment 1 needs 100+ labelled queries in `evaluation/intent/` (Phase 6).

## Next

Phase 5: routing and map integration. Also worth doing: a chat panel in the frontend calling `/chat`.
