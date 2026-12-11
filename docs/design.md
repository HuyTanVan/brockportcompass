# BrockportAI — design plan

This file has the original design plan of the project. It tells what the app must do and why.
The root [README](../README.md) tells how to run the app.
The [phase logs](phases/README.md) tell what we built and the status of each phase.

Some parts are plans, not finished work. The phase logs tell which parts are finished.

---

## 1. Product goals

A student should be able to ask:

- "I'm hungry. Where can I eat?"
- "I have \$12 and 20 minutes before class."
- "Find Asian food nearby."
- "Only show places that are open now."
- "Can I get there without a car?"
- "Show me somewhere closer."
- "What else is nearby?"

BrockportAI should:

1. Understand natural-language requests.
2. Extract structured intent, preferences, and constraints.
3. Use the student's current location when permission is granted.
4. Retrieve destinations from a curated, traceable location database.
5. Apply hard constraints before ranking candidates.
6. Rank suitable destinations using an explainable recommendation algorithm.
7. Calculate walking routes and display them on a map.
8. Preserve relevant context across follow-up messages.
9. Explain why each destination was recommended.
10. Handle missing, stale, or uncertain data honestly.

### What makes this more than an LLM wrapper?

The LLM is responsible for language understanding and conversational
interaction. It must **not invent destination facts, calculate
authoritative distances, decide whether a business is open, or fabricate
routes**.

The system's core decisions use real data and deterministic components:

| Component | Responsibility |
| --- | --- |
| PostGIS | Retrieves nearby destinations |
| Constraint filters | Remove unsuitable candidates |
| Recommendation algorithm | Ranks the remaining candidates |
| Routing engine | Calculates paths |
| LLM | Explains results using the structured output from the components above |

GPS, map rendering, and route calculation are not AI contributions by
themselves. The AI-related work is natural-language intent extraction,
context handling, and (if implemented and evaluated) learning or
adapting recommendation preferences.

---

## 2. User flow

Example:

1. The student opens BrockportAI.
2. The browser asks permission to access their location.
3. The student asks: *"I'm hungry and have \$12. I have 20 minutes before class."*
4. The frontend sends the message, session ID, and latest available coordinates to the backend.
5. The LLM extracts structured intent and constraints.
6. The backend retrieves nearby food destinations from PostGIS.
7. The backend filters candidates using known budget, opening-hours, and travel-time data.
8. The recommendation service ranks eligible candidates.
9. The routing service calculates walking routes for selected destinations.
10. The frontend displays the student's position, destination markers, route, and recommendation explanations.
11. The student can refine the request: *"Show me somewhere cheaper."*
12. The system preserves the relevant previous constraints and updates only the changed preference.

If location permission is denied, allow the student to search from a
selected campus building or manually chosen map location.

---

## 3. Technology stack

Use this stack unless a technical limitation justifies a documented change.

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite | Application UI |
| Styling | Tailwind CSS | Responsive interface |
| Map | MapLibre GL JS | Map, markers, route visualization |
| Map data | OpenStreetMap | Base map and geographic data |
| Backend | Python, FastAPI | REST API and application orchestration |
| Validation | Pydantic | Request/response schemas |
| LLM | Configurable provider (`LLM_PROVIDER`: OpenAI, Ollama, Gemini, …) | Structured intent extraction |
| Database | PostgreSQL + PostGIS | Destinations and geospatial queries |
| ORM / migrations | SQLAlchemy + Alembic | Database access and schema migrations |
| Routing | OSRM initially; custom A\*/Dijkstra experiments | Walking route calculation and algorithm comparison |
| Testing | Pytest, frontend test tooling | Unit and integration tests |
| Packaging | Docker / Docker Compose | Reproducible local environment |

### Important implementation notes

- Use MapLibre with a legitimate, configured tile style/provider. Do not
  assume the public OpenStreetMap tile servers are an unrestricted
  production tile-hosting service.
- Browser geolocation requires user permission and generally a secure
  context (HTTPS); `localhost` is normally allowed for development.
- Use `navigator.geolocation.watchPosition()` while the user actively uses
  navigation. Stop tracking with `clearWatch()` when navigation ends.
- Do not continuously store a student's location by default. Send
  coordinates only when needed for nearby search or route calculation.
- OSRM's public demo server is suitable for experimentation, not a
  production service with guaranteed availability. Document the routing
  provider and its limitations.
- OpenStreetMap data may not contain accurate opening hours, prices,
  accessibility details, or every pedestrian path. Treat unknown values
  as unknown.

---

## 4. High-level architecture

### 4.1 System overview

```mermaid
flowchart TB
    subgraph FE["Frontend · React + TypeScript + Vite"]
        direction LR
        ChatUI["Chat interface"]
        GeoAPI["Browser Geolocation API"]
        MapUI["MapLibre map"]
        Cards["Recommendation cards"]
    end

    subgraph BE["Backend · FastAPI (/api/v1)"]
        direction TB
        ChatSvc["Chat / conversation service"]
        Intent["LLM intent extraction"]
        Ctx["Context manager"]
        Search["Destination search service"]
        Filters["Constraint filtering"]
        Ranker["Recommendation ranking"]
        RouteSvc["Routing service"]
    end

    subgraph DB["PostgreSQL + PostGIS"]
        direction LR
        Locations[("Locations")]
        Attrs[("Categories / attributes")]
        Hours[("Opening hours / provenance")]
        Feedback[("Feedback")]
    end

    OpenAI[["OpenAI API"]]
    Routing[["Routing provider / pedestrian graph"]]

    ChatUI -- "message + session_id" --> ChatSvc
    GeoAPI -- "coordinates (optional)" --> ChatSvc
    ChatSvc --> Intent
    Intent <--> OpenAI
    ChatSvc --> Ctx
    ChatSvc --> Search
    Search <--> Locations
    Search --> Filters --> Ranker
    Ranker --> RouteSvc
    RouteSvc <--> Routing
    ChatSvc -- "structured response" --> Cards
    ChatSvc -- "markers + route GeoJSON" --> MapUI
    Cards -- "feedback" --> Feedback
```

| Layer | Pieces | Owns |
| --- | --- | --- |
| Frontend | Chat, geolocation, map, cards | Presentation, permission state, map state |
| Backend | Conversation, LLM, context, search, filters, ranking, routing | Validation, filtering, ranking, route selection |
| Data | PostGIS tables | Verified destinations, provenance, feedback |
| External | OpenAI, routing provider | Language understanding, path calculation |

### 4.2 Request workflow

Each chat message flows through the backend like this:

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant FE as Frontend
    participant API as FastAPI /chat
    participant LLM as LLM (OpenAI)
    participant CTX as Context manager
    participant PG as PostGIS
    participant REC as Filters + Ranker
    participant RT as Routing service

    S->>FE: Types a request
    FE->>API: message + session_id + optional coordinates
    API->>LLM: Parse intent
    LLM-->>API: Structured intent (untrusted)
    API->>API: Validate with Pydantic
    API->>CTX: Merge with session context
    CTX-->>API: Effective constraints
    API->>PG: Query nearby destinations
    PG-->>API: Candidates
    API->>REC: Apply hard constraints, then rank
    REC-->>API: Ranked results + scores + reason codes
    API->>RT: Calculate walking route
    RT-->>API: Route geometry or "no route"
    API-->>FE: Structured response (message, recommendations, route, warnings)
    FE-->>S: Render cards, markers, route
```

> **Rule:** The backend must remain responsible for validation, filtering,
> ranking, and route selection. Never trust raw LLM output as executable
> instructions or as verified factual data.

---

## 5. AI and recommendation design

### 5.1 Structured intent extraction

Use the LLM to convert a student's message into a validated Pydantic model.

Example input:

> "I'm hungry, have \$12, and need to be back in 20 minutes. I want Asian food."

Example extracted object:

```json
{
  "intent": "find_food",
  "budget": 12.0,
  "available_time_minutes": 20,
  "food_preference": ["Asian"],
  "transportation": "walking",
  "open_now": true
}
```

This is an example schema, not a claim that the LLM will always infer
every field correctly. Missing or ambiguous fields should remain `null`
or trigger a clarification question. Do not silently invent a budget,
preference, or travel mode.

Suggested fields:

| Field | Values |
| --- | --- |
| `intent` | `find_food`, `find_study_space`, `find_service`, `general` |
| `budget` | Optional numeric amount |
| `available_time_minutes` | Optional integer |
| `food_preference` | Optional list of strings |
| `transportation` | `walking`, `driving`, `cycling`, or `unknown` |
| `open_now` | Optional boolean |
| `accessibility_requirements` | Optional list |
| `location_reference` | `current_location`, a named place, or `unknown` |
| `follow_up_action` | Optional refinement to the previous request |

Use structured outputs or tool/function calling, then validate the result
with Pydantic. Handle malformed output and API errors gracefully.

### 5.2 Conversation context

Maintain a session-level context so follow-up messages refine the existing
request.

| Turn | Message | Effective constraints |
| --- | --- | --- |
| 1 | "Find food under \$12." | budget ≤ \$12 |
| 2 | "Only Asian food." | budget ≤ \$12, Asian |
| 3 | "Closer to me." | budget ≤ \$12, Asian, near latest location |

Do not let an unrelated new request inherit old constraints. Define and
test rules for when context is retained, replaced, or cleared. For the
first version, session context can be stored in the backend; persistent
user accounts are not required.

### 5.3 Candidate retrieval and hard constraints

Retrieve candidates from PostGIS using the user's coordinates and a
configurable search radius.

Apply hard constraints before ranking:

- Destination category matches the intent.
- Destination is reachable within the available time, when route estimates are available.
- Opening status satisfies the request, only when reliable hours data exists.
- Budget satisfies the request, only when price data is sufficiently reliable.
- Required accessibility attributes are present, only when verified.

> **Unknown is not the same as true.** If opening hours or price are
> unknown, do not claim the destination is open or within budget. Either
> exclude it when the constraint is strict or label the information as
> unverified.

### 5.4 Explainable ranking algorithm

Start with a deterministic weighted scoring model. Normalize each
component to a consistent range before combining them.

```text
score =
    w_distance   * distance_suitability +
    w_budget     * budget_suitability +
    w_preference * preference_match +
    w_quality    * quality_signal
```

| Component | Meaning |
| --- | --- |
| `distance_suitability` | Closer/reachable destinations score higher |
| `budget_suitability` | Destinations with reliable prices fitting the budget score higher |
| `preference_match` | Match with the student's requested category or cuisine |
| `quality_signal` | Optional, sourced quality signal such as a verified rating |

Requirements:

- Hard constraints must be applied before this score.
- Weights must be configurable, documented, and sum to 1.
- Missing data must not be treated as a perfect score.
- Return component scores and short reason codes for transparency.
- Do not invent ratings, prices, or opening hours.
- Establish a baseline before tuning weights.

Comparison methods:

1. Distance-only baseline.
2. Weighted rule-based ranking.
3. Context-aware hybrid: LLM intent extraction + hard constraints + weighted ranking.

Do not claim the hybrid is better until experiments support that conclusion.

---

## 6. Location tracking and maps

### Browser location

Use the browser Geolocation API:

| Method | Use |
| --- | --- |
| `getCurrentPosition()` | One-time location |
| `watchPosition()` | Continuous updates during active navigation |
| `clearWatch()` | Stop tracking |

Frontend responsibilities:

1. Ask for permission only when the user requests location-based features.
2. Show a clear location-permission state.
3. Display a current-location marker.
4. Update the marker when coordinates change.
5. Handle denied permission, unavailable location, and timeout.
6. Provide a manual location/building selection fallback.
7. Stop watching when navigation ends or the component unmounts.

Do not assume a location update arrives at a fixed interval. Device and
browser behavior varies.

### Map behavior

The map should display:

- Campus and nearby map area.
- Current student location.
- Recommended destinations.
- Selected destination.
- Walking route geometry.
- A way to recenter on the student's location.

Use GeoJSON for route and marker data where appropriate. Keep map state
separate from chat state.

### Routing

The current route API uses A* over the local campus pedestrian graph at
`data/graph/campus_pedestrian.json`. Its nodes are WGS 84 coordinates; edges
represent walkable connections and default to bidirectional. Edge length is
great-circle distance, and the heuristic is straight-line distance. The
algorithm returns the shortest path by distance, not by travel time or
accessibility. The graph data must be sourced and checked before routes are
available. Acquire it with
`docker compose exec backend python -m scripts.fetch_pedestrian_graph`; this
saves a dated raw Overpass response and generates the processed graph. Use
`--from-raw /data/raw/<snapshot>.json` to reprocess a saved response. Missing
graph data is reported as unavailable. If the nearest endpoint snaps are
disconnected, the API tries other graph nodes within 100 meters and uses them
only when a walking path exists; otherwise it returns no route. The current
snapshot is from 2026-11-23; a smoke test reached all 73 stored destinations
from the campus center. See
[the graph format and data workflow](../data/README.md#pedestrian-graph).

The endpoint snaps origin and destination to graph nodes within 100 meters.
Its GeoJSON geometry follows the graph nodes and reports each snap distance;
it does not draw an unverified connector from the requested coordinate.
OSRM remains an alternative if its configured profile and data support
walking. Never assume a default driving profile is suitable for pedestrians.

---

## 7. Data collection and dataset

### Initial dataset

Target at least **30 verified destinations** for the MVP. Start with SUNY
Brockport campus locations and relevant nearby destinations.

Potential categories: food / dining, study spaces, libraries, campus
services, buildings / landmarks. For the first release, prioritize food
and dining.

### Sources

- SUNY Brockport official website and campus directories.
- OpenStreetMap and Overpass Turbo.
- Direct verification of business details where practical.

| Resource | Link |
| --- | --- |
| OpenStreetMap | https://www.openstreetmap.org/ |
| Overpass Turbo | https://overpass-turbo.eu/ |
| PostGIS | https://postgis.net/ |
| MapLibre | https://maplibre.org/ |
| OSRM | https://project-osrm.org/ |

Record provenance for each destination:

- Source name and source URL, when available.
- Date collected.
- Date last verified.
- Fields that were directly verified.
- Fields that are missing or uncertain.

Do not scrape websites in violation of their terms. Do not fabricate
dataset records to reach the target count. Clearly label sample or
synthetic data used in development.

### Example location record

```json
{
  "name": "Example Dining Location",
  "category": "food",
  "latitude": 43.0,
  "longitude": -77.0,
  "price_level": null,
  "opening_hours": null,
  "attributes": {
    "cuisine": ["Asian"]
  },
  "source": "OpenStreetMap",
  "verified_at": null
}
```

> The coordinates above are placeholders, not a real destination. Replace
> them with verified data.

---

## 8. Database design

Use PostgreSQL with PostGIS. Store geographic points using an appropriate
SRID (normally WGS 84 / EPSG:4326). Add a spatial index.

```mermaid
erDiagram
    LOCATIONS ||--o{ RECOMMENDATION_FEEDBACK : receives
    LOCATIONS {
        uuid id PK
        varchar name
        varchar category
        text description
        geography location "Point, 4326 (GiST index)"
        smallint price_level "nullable"
        jsonb opening_hours "nullable"
        jsonb attributes
        varchar source_name
        text source_url
        timestamptz verified_at "nullable"
        timestamptz created_at
        timestamptz updated_at
    }
    RECOMMENDATION_FEEDBACK {
        uuid id PK
        varchar session_id
        uuid location_id FK
        varchar feedback "selected | dismissed | helpful | not_helpful"
        timestamptz created_at
    }
```

### `locations`

| Field | Type | Notes |
| --- | --- | --- |
| `id` | UUID | Primary key |
| `name` | VARCHAR | Display name |
| `category` | VARCHAR | food, library, study_space, service, etc. |
| `description` | TEXT | Optional description |
| `location` | GEOGRAPHY(Point, 4326) | Spatial point (GiST index) |
| `price_level` | SMALLINT, nullable | Only when supported by source data |
| `opening_hours` | JSONB, nullable | Structured or source-preserved hours |
| `attributes` | JSONB | Cuisine, amenities, accessibility, etc. |
| `source_name` | VARCHAR | Data source |
| `source_url` | TEXT | Optional provenance URL |
| `source_ref` | VARCHAR, unique | Stable source ID (e.g. `osm:node/123`); makes imports idempotent. *Added in Phase 2.* |
| `provenance` | JSONB | Collection date, source timestamp, verified/missing fields. *Added in Phase 2.* |
| `verified_at` | TIMESTAMPTZ, nullable | Last verification |
| `created_at` | TIMESTAMPTZ | Creation time |
| `updated_at` | TIMESTAMPTZ | Last update |

### `recommendation_feedback`

| Field | Notes |
| --- | --- |
| `id` | Primary key |
| `session_id` / `user_id` | Session ID, or optional user ID |
| `location_id` | References `locations.id` |
| `feedback` | `selected`, `dismissed`, `helpful`, `not_helpful` |
| `created_at` | Creation time |

Avoid collecting personally identifying information unless it is
necessary and explicitly justified.

### Dining menus

The current implementation stores date-specific meal periods and offerings
separately from reusable food catalog items. Menu items can include category,
description, nutrition values, dietary flags, ingredients, and allergens.
Offerings store their station and display order; optional prices are stored
with effective dates. See [the menu data workflow](../data/README.md#dining-menu-imports)
for the editor and API behavior.

### Conversation storage

For the MVP, store only the minimum session context needed to support
follow-up requests. Define retention behavior. Do not store continuous GPS
history by default.

---

## 9. API design

Use versioned routes under `/api/v1`.

### `POST /api/v1/chat`

Main conversational endpoint.

Example request:

```json
{
  "message": "I'm hungry and have $12",
  "session_id": "example-session",
  "location": {
    "latitude": 43.2123,
    "longitude": -77.9321
  }
}
```

> The coordinates above are illustrative only.

Example response:

```json
{
  "session_id": "example-session",
  "message": "Here are some nearby options that match your request.",
  "intent": {
    "intent": "find_food",
    "budget": 12.0,
    "transportation": "walking"
  },
  "recommendations": [
    {
      "location_id": "00000000-0000-0000-0000-000000000001",
      "name": "Example Location",
      "reason": "Matches the requested category.",
      "score": 0.82,
      "distance_meters": 450,
      "price_status": "unknown",
      "opening_status": "unknown"
    }
  ],
  "route": null,
  "warnings": [
    "Price information is not verified."
  ]
}
```

This is a contract example, not real destination data. Keep API responses
explicit about unknown values.

> **As implemented (Phase 4):** each recommendation carries `reasons` (a list of reason codes) plus
> component `score`s and `price_status` / `opening_status` / `accessibility_status`, instead of one
> `reason` string; the response also has `needs_clarification`. `intent` holds the effective (merged)
> constraints. Errors: 422 invalid input, 502 LLM unreachable, 503 LLM not configured. See
> [phase 4 log](phases/phase-4-llm-conversation.md).

### Other endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Health check |
| `GET` | `/api/v1/locations` | List/filter destinations |
| `GET` | `/api/v1/locations/nearby` | Find destinations near coordinates |
| `GET` | `/api/v1/locations/{id}` | Destination details |
| `GET` | `/api/v1/menus/locations` | Locations with available menu data |
| `GET` | `/api/v1/menus/{location_id}` | Date-bounded calendar data (`start_date`, `end_date`) |
| `GET` | `/api/v1/menus/editor/locations` | All active locations available to the menu editor |
| `GET` | `/api/v1/menus/items` | Active food-item catalog and associated details |
| `POST` | `/api/v1/menus/items` | Create a food catalog item |
| `PUT` | `/api/v1/menus/items/{item_id}` | Update a food catalog item and its associated details |
| `PUT` | `/api/v1/menus/{location_id}/{service_date}` | Replace a location's complete menu for one date |
| `POST` | `/api/v1/recommendations` | Rank candidates for structured constraints |
| `POST` | `/api/v1/routes` | Calculate route to a destination |
| `POST` | `/api/v1/feedback` | Record recommendation feedback |

`POST /api/v1/routes` accepts an origin coordinate and a stored
`destination_id`. It returns GeoJSON `LineString` geometry, distance, explored
node count, and endpoint snap distances. It returns 503 when graph data is
missing or invalid, 422 when an endpoint is outside graph coverage, and 404
when the destination or a connecting path does not exist.

Menu writes are currently public and do not require authentication. A
`PUT` for one location and service date replaces that date's submitted meals
and offerings; omitted meals are removed. Menu-item writes update the shared
catalog entry, so changes to a catalog item are reflected wherever it appears.

Use Pydantic request and response models. Validate coordinate ranges,
numeric limits, enum values, and request sizes. Do not expose API keys to
the frontend.

---

## 10. Frontend requirements

The root [README](../README.md#project-layout) shows the `frontend/src/` layout.

MVP interface:

- Chat panel for natural-language requests.
- Interactive map.
- Current-location marker.
- Recommendation cards.
- Destination details and data-confidence labels.
- Route display and navigation controls.
- Map location popups with menu access when that location has menus, and the route controls for the selected destination.
- A date-based menu calendar with a hide/show calendar toggle and a public editor for meals, offerings, and food-item details.
- Loading, empty, permission-denied, and error states.

Keep the UI usable on both desktop and mobile. Do not make the map the
only way to access recommendation details; provide accessible cards/list
content as well.

---

## 11. Backend structure

The root [README](../README.md#project-layout) shows the `backend/` layout.

- Keep business logic out of route handlers (`api/routes/` stays thin; logic lives in `services/`).
- Use dependency injection for database sessions and external services.
- Make LLM and routing providers replaceable so tests can use mocks.

---

## 12. Evaluation and research plan

This is an academic AI project. A working chatbot and map are not enough.
Build a test dataset, define ground truth, compare methods, and report
measured results.

### Experiment 1: Intent and constraint extraction

Create at least **100 labeled natural-language test queries** covering
different intents, budget expressions, time limits, food preferences,
transportation modes, missing or ambiguous information, and follow-up
messages and context changes.

Measure:

- Intent classification accuracy.
- Field-level precision, recall, and F1.
- Exact constraint match rate.
- Follow-up context retention and update accuracy.

Proposed target: at least 90% intent/constraint extraction accuracy. This
is a target to test, not an achieved result.

### Experiment 2: Recommendation quality

Compare: (1) distance-only baseline, (2) weighted rule-based ranking,
(3) context-aware hybrid system.

Create human-labeled relevance judgments for the test queries. Do not use
the system's own recommendations as ground truth.

Measure:

- Precision@K.
- NDCG@K.
- Constraint satisfaction rate.
- Preference satisfaction rate.
- Optional human feedback.

Report dataset size, labeling method, scoring method, and limitations. If
there are multiple annotators, document agreement.

### Experiment 3: Pathfinding

Compare A\* and Dijkstra on the same pedestrian graph and test cases.
Measure route length, execution time, number of explored nodes, and route
validity / reachability.

Use repeatable test conditions. Explain the heuristic used by A\* and why
it is admissible for the chosen edge-cost model.

### Experiment 4: Software validation

Test:

- Invalid and missing coordinates.
- Geolocation permission denied.
- Empty search results.
- Unknown prices and opening hours.
- No route available.
- LLM timeout or malformed output.
- Database unavailable.
- Follow-up messages that change or remove constraints.

Use unit tests and integration tests. Record test results and known
limitations.

### Initial project targets

These are planned completion criteria, not claims of completed work:

- 30+ real, verified destinations.
- 100+ labeled natural-language test queries.
- Three recommendation approaches compared.
- A\* and Dijkstra compared on the same graph.
- Interactive map with current location, destination markers, and route.
- Automated tests for core backend logic.
- Documented experiment results and limitations.

---

## 13. Instructions for the AI coding agent

Use this section as the operating instructions for an AI coding agent
working in this repository.

### General rules

1. Read the root README and this file before making changes.
2. Inspect the existing repository before creating or replacing files.
3. Work in small milestones; do not generate the entire application in one pass.
4. Before each milestone, summarize the files you plan to create or change.
5. Implement only the current milestone unless explicitly asked to continue.
6. Follow the architecture and API contracts in this file. If a change is necessary, explain why and update the documentation.
7. Prefer simple, maintainable code over unnecessary abstractions.
8. Use type hints in Python and strict TypeScript types.
9. Keep secrets in environment variables. Never commit `.env` files or API keys.
10. Never invent real destinations, coordinates, prices, ratings, opening hours, or route data.
11. Clearly label mock data and placeholders.
12. Do not claim a feature or test works unless it has actually been run and verified.
13. Add or update tests for every meaningful backend behavior.
14. Run relevant tests, linters, and type checks after changes. Report failures honestly.
15. Do not silently delete existing work or overwrite configuration without explaining the impact.

### AI-specific rules

- Use the LLM for language understanding and conversational response generation.
- Validate all LLM outputs with Pydantic.
- Treat LLM output as untrusted input.
- Do not let the LLM invent or directly determine authoritative business facts.
- Do not let the LLM calculate authoritative distance or routes.
- Keep recommendation filtering and ranking deterministic and testable.
- Use mocked LLM responses in automated tests.
- Make prompts and model configuration easy to inspect and version.
- Log useful diagnostics without logging API keys or unnecessary sensitive user data.

### Location and privacy rules

- Request browser location permission only when needed.
- Provide a manual location fallback.
- Do not persist continuous location history by default.
- Stop geolocation tracking when it is no longer needed.
- Validate coordinates on the backend.
- Do not claim GPS accuracy that the device has not provided.

### Required response after each coding task

The agent should report:

1. What it implemented.
2. Files created or modified.
3. Commands/tests run and their actual results.
4. Any known issues or incomplete work.
5. The next recommended milestone.

---

## 14. Environment variables

Create `.env.example` files. Do not commit actual credentials.

**Backend** (`backend/.env.example`):

```dotenv
APP_ENV=development
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/brockportai
LLM_PROVIDER=openai
LLM_MODEL=
LLM_API_KEY=
CORS_ORIGINS=http://localhost:5173
```

**Frontend** (`frontend/.env.example`):

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

Only expose non-secret configuration to the frontend. API keys must remain
on the backend.

---

## 15. Definition of done

A feature is complete only when:

- Its behavior matches the documented requirement.
- Inputs are validated and errors are handled.
- Relevant tests are added and pass.
- The frontend has loading, empty, and error states where applicable.
- No secret or fabricated real-world data is introduced.
- Documentation is updated.
- The agent reports what it actually tested.

---

## 16. Known risks and limitations

- OpenStreetMap coverage and pedestrian paths may be incomplete.
- Business hours and prices can change and may be unavailable.
- Browser location accuracy varies by device and environment.
- Indoor navigation is outside the initial scope.
- Public routing services may have usage limits and no uptime guarantee.
- LLM output can be incorrect; structured validation and deterministic checks are required.
- Recommendation quality depends on the quality of the labeled evaluation dataset.
- A small dataset may not support strong claims about general recommendation performance.

The final report should discuss these limitations rather than hiding them.
