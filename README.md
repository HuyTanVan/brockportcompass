# Brockport Campus Compass 

### AI-Powered Context-Aware Campus Recommendation & Navigation System

> **Your AI Campus Discovery Assistant**

Brockport Campus Compass is a conversational campus companion for SUNY Brockport.
Students describe what they need in natural language, and the system
uses their current location, preferences, constraints, and verified
campus data to recommend relevant destinations and display walking
directions on an interactive map.

![Brockport Campus Compass: the chat panel and the campus map](docs/images/ui.png)

The LLM only changes the message into structured constraints.
The database and normal code do the search, the filters, the ranking and the routes.
Thus, the LLM cannot invent a place, a price, opening hours or a route.

## Features

### Ask AI what you want
- Write what you need in normal language, for example "I'm hungry and have $12" or "Where can I study?".
- BCC finds food, study spaces, campus services (bank or ATM, pharmacy, post office, clinic, groceries) and recreation places.
- It understands your budget, how much time you have, the type of food you want, "open now", wheelchair access and "closer".
- Chips under each answer show what BrockportAI understood, so you can see if it understood you correctly.
- You can ask follow-up questions, for example "Show me somewhere cheaper". BrockportAI keeps your other conditions.

### Recommendations
- Each recommendation shows the distance and the walking time.
- Each recommendation shows why it was chosen, for example "Within budget", "Open now" or "Fits your time".
- If data is missing, BrockportAI tells you, for example "Price unknown" or "Hours unknown".
- A "Verified" label shows places that a developer checked by hand.
- All places, prices, hours and routes come from the database, not from the AI.

### Your location
- Share your device location. BrockportAI updates it while you move.
- If you do not want to share your location, pick a spot on the map.
- You can stop sharing your location at any time.

### Campus map
- A button moves the map back to your position.
- Click a location to open its details. The popup includes a **Menu** button when menu data is available for that location.

### Walking routes
- Find a walking route from your current or picked location to the selected place. The route controls are inside the location popup.
- The route updates when your location changes.

### Nearby places
- View a list of places near you, from the nearest to the farthest.
- Filter the list by category (food, library, service and so on)
- View operation hours, price, wheelchair access, services inside, and etc.

### Dining hall menus
- Open **Menu calendar** to browse menus for Brockway and Harrison dining halls, The Square, and TRAX by date. You can also open a location's calendar from its map popup when that location has menu data.
- A green dot marks dates with menu data. Use **Hide calendar** to expand the selected day's menu; **Show calendar** restores the date grid.
- Select **Edit menus** to add menus for any active location, including locations with no menu yet. Add or edit a date's meal periods and times, food offerings, stations, and prices, or remove offerings, meals, or the whole day's menu.
- Create or edit food catalog items with descriptions, categories, nutrition, dietary flags, ingredients, and allergens. The food-item selector is searchable.
- Menu editing is currently public and does not require sign-in; anyone with access to the app can change menu data.

## Quick start

You need Docker Desktop, or Docker Engine with Compose v2.

```bash
git clone <repo-url> && cd <repo>
docker compose up --build
docker compose exec backend python -m scripts.import_locations   # once: load the places into the database
```

| Service | URL |
| --- | --- |
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000/api/v1/health (API docs: http://localhost:8000/docs) |
| PostgreSQL + PostGIS | `localhost:5433`, user `postgres`, password `postgres`, database `brockportai` |

- The database uses port 5433, so it does not clash with a local PostgreSQL. To change it: `DB_HOST_PORT=5432 docker compose up`.
- The backend and frontend reload when you change the code.
- The backend runs `alembic upgrade head` when it starts. Add each schema change as an Alembic migration.
- To preload dining hall menus, import the menu CSV files (see [data/README.md](data/README.md)). You can also add menus directly from the calendar's **Edit menus** mode.

### Chat (LLM) setup

LLM settings are local to each checkout: use the ignored root `.env` file for Docker,
or `backend/.env` when running the backend outside Docker. Do not commit API keys.

To use local Ollama, install and start [Ollama](https://ollama.com/) on the host and
download a model:

```bash
ollama pull qwen3:1.7b
```

For Docker, set these values in your root `.env`:

```dotenv
LLM_PROVIDER=ollama
LLM_MODEL=qwen3:1.7b
```

Compose connects to Ollama at `http://host.docker.internal:11434`; outside Docker,
Ollama defaults to `http://localhost:11434`.

For OpenAI, use a separate local `.env` with:

```dotenv
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=<key>
```

Restart the backend after changing settings. See `backend/.env.example` for provider
options.

### Common commands

```bash
docker compose exec backend pytest                              # backend tests (they use a separate test database)
docker compose exec frontend npm test                           # frontend tests
docker compose exec backend python -m scripts.fetch_osm         # get places from OpenStreetMap
docker compose exec backend python -m scripts.fetch_pedestrian_graph   # get the walking paths for routes
docker compose exec backend alembic revision --autogenerate -m "msg"   # new migration
docker compose up -d --build -V frontend                        # after a change to package.json
docker compose down                                             # stop
docker compose down -v                                          # stop and delete the database data
```

### Run without Docker

The database still runs in Docker. The backend uses Python 3.11 or newer in `backend/.venv`.

```bash
docker compose up -d db

cd backend
python -m venv .venv               # once
.venv\Scripts\Activate.ps1         # PowerShell. Git Bash: source .venv/Scripts/activate. macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # once
alembic upgrade head && uvicorn app.main:app --reload

cd ../frontend && npm install && npm run dev
```

With [uv](https://docs.astral.sh/uv/): `uv venv --python 3.12`, `uv pip install -r requirements.txt`, then `uv run uvicorn app.main:app --reload`.

If PowerShell does not let you run `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

## Project layout

```text
backend/
  app/
    api/routes/        HTTP endpoints: health, chat, locations, recommendations, routes, menus, feedback
    services/
      llm/             the LLM providers, the prompt and the intent extractor
      conversation/    the chat flow and the session constraints
      locations/       place search and data import
      recommendation/  filters and ranking
      routing/         A* and Dijkstra on the walking graph
      menus/           dining hall menus
    models/, schemas/  database tables (SQLAlchemy) and API data (Pydantic)
  alembic/             database migrations
  scripts/             data fetch and import scripts
  tests/               unit and integration tests
frontend/src/          React + TypeScript + Vite app (chat, map, cards, menu calendar)
data/                  raw data, processed places and the walking graph (see data/README.md)
evaluation/            test cases for the experiments
docs/                  design plan, phase logs and other notes
```

## Documents

- [docs/design.md](docs/design.md): the design plan. It has the goals, the architecture, the API, the database, the evaluation plan and the rules for AI coding agents.
- [docs/phases/README.md](docs/phases/README.md): the status of each phase, and a log of what we built.
- [docs/recommendation.md](docs/recommendation.md): how the filters and the ranking work.
- [data/README.md](data/README.md): the data sources, the import steps and the walking graph.
