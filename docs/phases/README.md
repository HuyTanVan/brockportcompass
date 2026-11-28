# Phase log

One file per phase from the roadmap in the root README (section "Phases").
Each log records what was built, key decisions and why, how to check it,
and anything left open, so the state of the project at each step is clear
when looking back.

| Phase | Status | Commit | Log |
| --- | --- | --- | --- |
| 0 — Project setup | Done | `5a6b425` (2026-11-11) | [phase-0-setup.md](phase-0-setup.md) |
| 1 — Map and location | Done | `3877316` (2026-11-11) | [phase-1-map-location.md](phase-1-map-location.md) |
| 2 — Dataset and database | Done (data checking pending) | `5738c73` (2026-11-13) | [phase-2-dataset-db.md](phase-2-dataset-db.md) |
| 3 — Recommendation baseline | Done | `feecf8c` (2026-11-13) | [phase-3-recommendation.md](phase-3-recommendation.md) |
| 4 — LLM + conversation | Done; improvements in progress (`phase-4-llm-improvements`) | `ea0ead0` (2026-11-13) + chat panel follow-up (2026-11-17) | [phase-4-llm-conversation.md](phase-4-llm-conversation.md) |
| 5 — Routing | Not started | — | — |
| 6 — Evaluation | Not started | — | — |

## Template for new phases

```markdown
# Phase N — Title

**Status:** … · **Branch:** … · **Commit:** … · **Date:** …

## Goal
## What was built
## Key decisions
## How to verify
## Tests
## Open items / known issues
## Next
```
