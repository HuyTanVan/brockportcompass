# Phase 0 — Repository and project setup

**Status:** Done · **Commit:** `5a6b425` "Phase 0: project setup with Docker Compose" · **Date:** 2026-11-11

## Goal

A new developer can clone the repo, follow the README, start the app, and
reach the health endpoint.

## What was built

- **Docker Compose** (`docker-compose.yml`) with three services:
  - `db`: PostgreSQL + PostGIS, published on host port **5433** (avoids clashing with a local Postgres; override with `DB_HOST_PORT`).
  - `backend`: FastAPI on `:8000`, source bind-mounted with auto-reload, runs `alembic upgrade head` on start.
  - `frontend`: Vite dev server on `:5173`, source bind-mounted.
- **Backend skeleton**
  - `app/main.py`: app factory, CORS, routers under `/api/v1`.
  - `app/core/config.py` (pydantic-settings), `app/core/logging.py`.
  - `app/database/session.py`: SQLAlchemy engine/session + `get_db` dependency.
  - `app/api/routes/health.py`: `GET /api/v1/health`, reports `ok` or `degraded` depending on whether the database is reachable.
  - Alembic wired up (`alembic.ini`, `alembic/env.py`), no migrations yet.
- **Frontend skeleton**: React 18 + TypeScript + Vite + Tailwind v4; `App.tsx` shows backend/database status; `services/api.ts` is the API client.
- `.gitignore`, `.env.example` for backend and frontend, README quick start.

## Key decisions

- Everything runs through Docker Compose so setup is one command.
- DB on port 5433, not 5432, to avoid local Postgres conflicts.
- The OpenAI key (Phase 4) goes in a git-ignored root `.env`, forwarded to the backend only.

## How to verify

```bash
docker compose up --build
# http://localhost:8000/api/v1/health  -> status ok
# http://localhost:5173                -> shows backend/database status
```

## Tests

- `backend/tests/unit/test_health.py`
  - health is ok when the database is reachable
  - health is degraded when the database is unavailable

## Open items

- "Create GitHub repository" is still unchecked in the README roadmap.
