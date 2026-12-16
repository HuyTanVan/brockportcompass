# Phase 4 — LLM intent extraction and conversation

**Status:** Done; tested with a mocked LLM and against the real OpenAI API · **Branch:** `phase-4-llm-conversation` (from `phase-3-recommendation`) · **Started:** 2026-11-13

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

- [x] **Tested against the real OpenAI API** (2026-11-13), see "Real API check" below.
- [ ] "Show me somewhere cheaper" without an amount does nothing useful, because there's no price data. The prompt leaves the budget empty rather than guessing.
- [x] `available_time_minutes` is total outing time; recommendations account for a round-trip walk and reserve 10 minutes for eating on food searches (see Phase 3).
- [ ] Searching from a named place (`location_reference`) is extracted but not used yet.
- [ ] Sessions live in memory: lost on restart, and not shared if more than one backend process runs.
- [x] Chat UI, see the addendum below.
- [ ] Experiment 1 needs 100+ labelled queries in `evaluation/intent/` (Phase 6).

## Addendum: chat panel (frontend), 2026-11-13

Built after the Phase 4 commit (`ea0ead0`), on the same branch, and committed as a follow-up on 2026-11-17.

- **Sidebar tabs:** "Chat" (default) and "Nearby" (the Phase 2 list). On the Chat tab the map shows the latest reply's recommendations. Before any reply, or on Nearby, it shows the nearby places.
- **`components/Chat/ChatPanel.tsx`:**
  - Message list (`aria-live`) and example prompts.
  - A hint when there's no location.
  - Enter sends, Shift+Enter adds a new line, 1000-character limit.
  - "New conversation" button.
  - Chips showing what the assistant understood (budget, cuisine, time…).
  - Data notes (backend warnings) in a collapsible section.
- **`components/RecommendationCard/RecommendationCard.tsx`:**
  - Rank, name, score, distance and "≥ N min walk" (a straight-line lower bound).
  - Reason codes as plain-language tags, with cautions in grey.
  - A Verified / Unverified badge.
  - Clicking a card selects the place on the map.
- **`hooks/useChat.ts`:**
  - Keeps the session ID from the first reply; nothing is persisted, and "New conversation" drops the ID.
  - One request at a time; aborted on unmount or reset.
  - Errors in plain language: 503 "not set up (no OpenAI key)", 502 "AI not responding", network "can't reach server".
- `services/api.ts`: `ApiError` (status + backend `detail`), `sendChat()`. `types/chat.ts` mirrors the backend schemas.
- `CampusMap` now takes `MapPoint` (id, name, category, coordinates), so both destinations and recommendations can be drawn.

Tests: **23 passed** (`npm test`), including `hooks/useChat.test.ts` (session reuse, ignoring empty or duplicate sends, error text, reset) and `components/Chat/ChatPanel.test.tsx` (Enter to send, example prompts, location hint, cards/reasons/errors, select, reset, chips). `tsc --noEmit` is clean and `vite build` succeeds.

Not checked in a browser: the Chrome extension wasn't connected, and without an OpenAI key the live panel will only show the "not set up" message.

## Real API check, 2026-11-13

Model `gpt-4o-mini-2024-07-18`, prompt `intent-v1`, one session, from the campus center. About 2–3.5 s per call.

| Message | Understood | Top results |
| --- | --- | --- |
| "I'm hungry and have $12, I need to be back in 20 minutes" | food, budget 12, 20 min (new request) | Brockway Hall, Harrison Dining Hall, Abbott's |
| "only pizza" | refine → + pizza, budget/time kept | Brockway, Harrison, Mark's Pizzeria |
| "closer to me" | refine → prefer_closer, rest kept | Brockway, Harrison, Mark's |
| "actually, where can I study?" | new request, study space, old constraints dropped | Drake Memorial Library (58 m) |
| "asdkjh qwe" | clarification question, context unchanged | none |

Findings and fixes:

- **Key in `backend/.env` was ignored.** Compose passes `OPENAI_API_KEY=""` when the root `.env` doesn't have it, and environment variables beat `.env`. Fixed with `env_ignore_empty=True` in `config.py`; both locations work now (README updated).
- **The reply wording sounded like a promise.** "places to eat (under $12…)" read as if the places were confirmed under $12 while price is unknown. Replies now say "You asked for: pizza, budget $12." and fix singular/plural ("I found 1 study space").
- **For gibberish, the model returned `reset` plus a clarification question.** The question is handled first, so the context is *not* cleared. That's the intended behaviour.
- **For "pizza", the dining halls still rank above the pizza places** (known Phase 3 issue: unknown cuisine scores 0.5 and they're much closer). Leave until the Phase 6 evaluation.

## UI theme (branch `ui-school-theme`, 2026-11-17)

- School green `#00533E` (`brand-700`) plus a gold accent are defined as Tailwind `@theme` tokens in `frontend/src/index.css`.
- Header is green with a gold underline. The sidebar tabs use green as the active state.
- Chat has bubble messages, an assistant avatar, a typing indicator, example chips and a rounded input with an icon send button.
- Recommendation cards have a rank badge (gold for #1) and a score bar.
- No behaviour changes, and all frontend tests still pass. The map marker colours were left alone.

## Dataset expansion (branch `ui-school-theme`, 2026-11-17)

- The OSM import now also pulls:
  - services: banks, ATMs, the post office, pharmacies, clinics, grocery stores
  - recreation
  - named campus buildings
  - residence halls
- Dataset went from 17 to 69 records. Category rules are in `services/locations/osm.py` (`classify`).
- The `general` intent no longer recommends `residence` or `campus_building` records (`NOT_DESTINATIONS`).
- `find_service` now returns results, and its warning says what services cover.
- Map pins are coloured by category.
- `data/manual/campus_verification.csv` (one row per record) is a checklist for collecting hours, prices, accessibility and study spaces by hand. Instructions are in `data/manual/README.md`. Filled in by hand the same day.
- `scripts.apply_manual` (`services/locations/manual.py`) merges the CSV onto the OSM records and validates hours, prices and dates.
  - A record is verified only with `still_exists = yes`, a source and a date.
  - Result: 73 records, 71 verified, 2 duplicates dropped, 6 campus food spots added from the building notes.
- `scripts.import_locations --prune` removes dropped records from the DB.
- Hours parser now supports `<days> unknown`, so partly known hours aren't read as closed.
- Study spaces are now libraries plus anything marked `study_space = yes` (Seymour Union, Fannie Barrier Williams).
- `typical_meal_usd` now decides budget fit when present.
- Nearby list details show what's inside, accessibility and study notes, and the checked source.
- Tests: backend 107, frontend 23, all passing.

## LLM improvements: intent eval set (branch `phase-4-llm-improvements`, 2026-11-18)

Goal: measure the extractor before changing the prompt, so every prompt version has a score.

- `evaluation/intent/cases.jsonl` has 44 labeled messages covering:
  - food, cuisine vocabulary, budget, time, open now, accessibility, transport and location reference
  - study spaces and services (with the `service_type` we want), recreation and clarification
  - prompt injection and 9 follow-ups with a previous request
- `backend/scripts/eval_intent.py` runs them against the real extractor and writes JSON plus a Markdown summary to `evaluation/results/`. Rules are in `evaluation/intent/README.md`. In short:
  - a field the case doesn't list must come back empty
  - `food_preference` is scored by which dataset tags it reaches, not the exact word
- Compose now mounts `./evaluation` so the eval runs in Docker too.
- Tests: `tests/unit/test_eval_intent.py` covers the scoring rules (backend unit tests: 92 passing).

Baseline `intent-v1`, gpt-4o-mini-2024-07-18, 44 cases × 3 runs
(`evaluation/results/intent-v1-gpt-4o-mini-2024-07-18-20261118-135216.md`):

| | Passed |
| --- | --- |
| All cases | 88/132 (67%) |
| Cases the current schema can express | 88/111 (79%) |
| Cases tagged `vocab` (words that don't match the data) | 3/18 (17%) |
| Services (need `service_type`) | 0/15 |
| Recreation (needs `find_recreation`) | 0/6 |
| Follow-ups, time, study, open now, remove, reset | 100% |

What fails:

- **The model passes on the student's exact word.** `tacos`, `chicken wings`, `sub` and `dining hall` (→ `campus_dining`) reach nothing in the data, so Taco Bell, the wing places, Subway and the dining halls never get a cuisine match.
- **It asks questions too often.**
  - "where's the nearest ATM?" → "Are you looking for an ATM on campus?"
  - "I need to buy groceries" → "What type of groceries…?"
  - "where can I get dinner" → "What type of dinner…?"
  - "a beer and watch the game" → `general` plus a question.

  Each of these blocks a search that would have worked.
- **"something under ten dollars" → `general`** every time, instead of food.
- **Services have no sub-type.** "prescription", "mail a package" and "sprained ankle" all become `find_service`, with nothing to tell a pharmacy from the post office.

## LLM improvements: intent-v2 and intent-v3 (branch `phase-4-llm-improvements`, 2026-11-18)

What changed:

- **Food vocabulary in the prompt.**
  - `prompts.FOOD_TERMS` lists the dataset's cuisine and food-amenity tags plus the ranker's group names, with mapping examples (tacos → mexican, chicken wings → wings, sub → subs, dining hall → campus_dining).
  - Words not in the list stay as the student said them.
  - `tests/unit/test_prompts.py` fails if the dataset gains a food tag the prompt doesn't list.
- **Meals are not preferences.** "breakfast" and "lunch" are tagged on only a few records, so a preference would score every untagged place as a mismatch. Eval case food-14 now expects no preference.
- **`service_type`** (`bank`, `pharmacy`, `post_office`, `clinic`, `grocery`):
  - added to `ExtractedIntent`, `Constraints` and `RecommendationRequest`
  - kept on refine and clearable through `remove_constraints`
  - a hard filter on the record's `kind` (`filters.SERVICE_KINDS`; ATM → bank). Mismatches show up as `service_type_mismatch`.
  - Replies name it ("I found 2 pharmacies"), and the chat chip says "Pharmacy".
- **`find_recreation`** intent → `recreation` category (stadium and Tuttle complex), with a coverage warning.
- **Search, don't ask.** A clarification question is only asked when no intent fits. "Is there a …" and "which … is closest" count as searches. Money with nothing else named counts as food.
- Frontend: `Intent` and `Constraints` types updated. The chips show service type and recreation, and food words appear without underscores.
- The eval loader now skips `//` and `/* */` comment lines in `cases.jsonl`.

Results (gpt-4o-mini-2024-07-18, 44 cases × 3 runs):

| Prompt | All cases | Vocab cases | Services | Recreation |
| --- | --- | --- | --- | --- |
| intent-v1 | 67% | 17% | 0% | 0% |
| intent-v2 | 89% | 67% | 100% | 50% |
| intent-v3 | **96%** | 94% | 100% | 100% |

Notes:
- Between v1 and v2, two expectations changed: food-14 (breakfast → no preference) and food-17 (sushi → `asian`, following the new prompt rule). v1 would score slightly lower on the current cases.
- Still failing in v3:
  - "cheap eats nearby?" sets `prefer_closer` (2 of 3 runs). This is defensible.
  - "which dining hall is closest" searches food but doesn't add `campus_dining`.

  Both were left alone to avoid tuning the prompt to the test set.

Tests: 102 backend unit tests pass, and 33 frontend tests pass with `tsc` clean. 2026-11-24: full backend suite in Docker (unit + integration) **129 passed**.

Open: the eval set is small and was written by us, so the same prompt can overfit to it. Add fresh messages, ideally from real users, before Phase 6.

### 2026-11-30: local model option (Ollama)

- The extractor can now use any OpenAI-compatible server. New settings:
  - `OPENAI_BASE_URL`, e.g. Ollama at `http://localhost:11434/v1`. With it set, `OPENAI_API_KEY` can stay empty.
  - `LLM_NO_THINK`, which appended Qwen3's `/no_think` switch to the system prompt (did not work; replaced 2026-12-02, see below).
- Target model is `qwen3:1.7b`, picked to fit in about 2 GB of RAM. Docker reaches the host's Ollama through `host.docker.internal`.
- Setup commands are in `data.txt`, the example config is in `backend/.env.example`, and 5 new unit tests were added (125 unit tests pass).
- Not run yet: the intent eval against `qwen3:1.7b`, to compare with gpt-4o-mini's 96%.

### 2026-11-30: provider-neutral LLM config

- **Switching provider means changing three env vars:** `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY`.
  - Presets in `app/services/llm/providers.py` cover openai, ollama, gemini, groq, openrouter, deepseek, mistral and together.
  - `custom` takes any OpenAI-compatible `LLM_BASE_URL`.
- **Optional settings:**
  - `LLM_BASE_URL` overrides the provider's endpoint.
  - `LLM_TIMEOUT_SECONDS` defaults to 20 s for cloud providers and 120 s for local ones.
  - `LLM_NO_THINK` turns on automatically for qwen3 models.
- **Backwards compatible:** the old `OPENAI_*` names still work as aliases.
- **Docker:** Compose sets `OLLAMA_HOST=http://host.docker.internal:11434`, so `LLM_PROVIDER=ollama` works in Docker with no extra lines.
- **Claude is not included.** The skill guidance is to call Claude through the Anthropic SDK, not an OpenAI-compatible shim, so it would need its own small extractor class. The commented-out Claude stub in `intent_extractor.py` was removed; it passed an Anthropic client into the OpenAI extractor and would not have worked.
- **Eval output:** results now record `provider` in `meta`.

### 2026-12-02: LLM layer refactor + working no-think

- **Bug:** `LLM_NO_THINK` did nothing. Tested on Ollama 0.40 with `qwen3:1.7b`:
  - Ignored on Ollama's `/v1` endpoint: the `/no_think` text (in the system prompt or the user message) and `think: false`. All of these still produced about 400 reasoning tokens.
  - Works: only `reasoning_effort: "none"`.
  - The no-think switch is now sent as that request field, not as prompt text. Result: 23.5 s → 10.4 s per extraction.
- **Split into three layers:**
  - `providers.py`: a `Provider` class (subclasses `OllamaProvider` and `CustomProvider`) in a `PROVIDERS` registry. Each provider owns its endpoint, whether it needs a key, its timeout, and its no-think params. Adding a provider is one entry.
  - `client.py` (new): `LLMClient.parse(messages, schema)`. This is the only code that touches the openai SDK, and it maps errors to `LLMError` / `LLMUnavailableError` / `InvalidLLMOutputError`.
  - `intent_extractor.py`: `OpenAIIntentExtractor` → `LLMIntentExtractor(llm: LLMClient)`. It holds prompts and logging only.
- **No-think support by provider:**
  - Supported on ollama, gemini and groq. Auto-on when the model name contains `qwen3`.
  - On other providers, setting it logs a warning and is ignored, so no unknown field is sent.
  - Gemini and groq were not tested live.
- `main.py` against `qwen3:1.7b`: 9/10, about 8 s per message. The one miss was "I want some coffee" → `find_service`. 134 unit tests pass.

### 2026-12-03: budget only when stated (intent-v4)

- **Bug:** `qwen3:1.7b` returned `budget = 20.0` for "I have x dollars, I need to be back in 20 minutes". It took the number from the time. A prompt edit that listed "dollars" as an example made this worse.
- **Prompt (`intent-v4`):** the budget needs a number written with the money. "x dollars" or "some money" gives null, and a time number is never a budget. On its own, this did not fix `qwen3:1.7b` (still 20.0 in 3 of 3 runs).
- **Code check:** `LLMIntentExtractor` now keeps `budget` only if the message states that amount next to `$`, "dollars", "bucks" or "usd". Digits and the number words one to twenty, thirty, forty, fifty and hundred count. 9 new unit tests; 145 unit tests pass.
- **Case `food-01`:** now "x dollars", expecting `budget: null`. It passes 3 of 3 runs on `qwen3:1.7b`.

## Next

Phase 5: routing and map integration.
