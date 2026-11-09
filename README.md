# BrockportAI

## AI-Powered Context-Aware Campus Recommendation & Navigation System

> **Tagline:** Your Campus. Your AI. Your Way.

BrockportAI is a conversational campus companion for SUNY Brockport.
Students describe what they need in natural language, and the system
uses their current location, preferences, constraints, and verified
campus data to recommend relevant destinations and display walking
directions on an interactive map.

The initial release focuses on **food discovery and walking
navigation**. The architecture should allow future expansion to study
spaces, libraries, campus services, events, and other points of
interest.

------------------------------------------------------------------------

## 1. Product goals

A student should be able to ask:

-   "I'm hungry. Where can I eat?"
-   "I have \$12 and 20 minutes before class."
-   "Find Asian food nearby."
-   "Only show places that are open now."
-   "Can I get there without a car?"
-   "Show me somewhere closer."
-   "What else is nearby?"

BrockportAI should:

1.  Understand natural-language requests.
2.  Extract structured intent, preferences, and constraints.
3.  Use the student's current location when permission is granted.
4.  Retrieve destinations from a curated, traceable location database.
5.  Apply hard constraints before ranking candidates.
6.  Rank suitable destinations using an explainable recommendation
    algorithm.
7.  Calculate walking routes and display them on a map.
8.  Preserve relevant context across follow-up messages.
9.  Explain why each destination was recommended.
10. Handle missing, stale, or uncertain data honestly.

### What makes this more than an LLM wrapper?

The LLM is responsible for language understanding and conversational
interaction. It must **not invent destination facts, calculate
authoritative distances, decide whether a business is open, or fabricate
routes**.

The system's core decisions should use real data and deterministic
components:

-   PostGIS retrieves nearby destinations.
-   Constraint filters remove unsuitable candidates.
-   A recommendation algorithm ranks the remaining candidates.
-   A routing engine calculates paths.
-   The LLM explains results using the structured output from those
    components.

GPS, map rendering, and route calculation are not AI contributions by
themselves. The AI-related work is natural-language intent extraction,
context handling, and (if implemented and evaluated) learning or
adapting recommendation preferences.

------------------------------------------------------------------------

## 2. User flow

Example:

1.  The student opens BrockportAI.
2.  The browser asks permission to access their location.
3.  The student asks: "I'm hungry and have \$12. I have 20 minutes
    before class."
4.  The frontend sends the message, session ID, and latest available
    coordinates to the backend.
5.  The LLM extracts structured intent and constraints.
6.  The backend retrieves nearby food destinations from PostGIS.
7.  The backend filters candidates using known budget, opening-hours,
    and travel-time data.
8.  The recommendation service ranks eligible candidates.
9.  The routing service calculates walking routes for selected
    destinations.
10. The frontend displays the student's position, destination markers,
    route, and recommendation explanations.
11. The student can refine the request: "Show me somewhere cheaper."
12. The system preserves the relevant previous constraints and updates
    only the changed preference.

If location permission is denied, allow the student to search from a
selected campus building or manually chosen map location.

------------------------------------------------------------------------

## 3. Technology stack

Use this stack unless a technical limitation justifies a documented
change.

  -----------------------------------------------------------------------
  Layer                   Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                React, TypeScript, Vite Application UI

  Styling                 Tailwind CSS            Responsive interface

  Map                     MapLibre GL JS          Map, markers, route
                                                  visualization

  Map data                OpenStreetMap           Base map and geographic
                                                  data

  Backend                 Python, FastAPI         REST API and
                                                  application
                                                  orchestration

  Validation              Pydantic                Request/response
                                                  schemas

  LLM                     OpenAI API              Structured intent
                                                  extraction and
                                                  conversational
                                                  responses

  Database                PostgreSQL + PostGIS    Destinations and
                                                  geospatial queries

  ORM / migrations        SQLAlchemy + Alembic    Database access and
                                                  schema migrations

  Routing                 OSRM initially; custom  Walking route
                          A\*/Dijkstra            calculation and
                          experiments             algorithm comparison

  Testing                 Pytest, frontend test   Unit and integration
                          tooling                 tests

  Packaging               Docker / Docker Compose Reproducible local
                                                  environment
  -----------------------------------------------------------------------

### Important implementation notes

-   Use MapLibre with a legitimate, configured tile style/provider. Do
    not assume the public OpenStreetMap tile servers are an unrestricted
    production tile-hosting service.
-   Browser geolocation requires user permission and generally a secure
    context (HTTPS); localhost is normally allowed for development.
-   Use `navigator.geolocation.watchPosition()` while the user actively
    uses navigation. Stop tracking with `clearWatch()` when navigation
    ends.
-   Do not continuously store a student's location by default. Send
    coordinates only when needed for nearby search or route calculation.
-   OSRM's public demo server is suitable for experimentation, not a
    production service with guaranteed availability. Document the
    routing provider and its limitations.
-   OpenStreetMap data may not contain accurate opening hours, prices,
    accessibility details, or every pedestrian path. Treat unknown
    values as unknown.

------------------------------------------------------------------------

## 4. High-level architecture

``` text
React + TypeScript frontend
  |
  |-- Chat interface
  |-- Browser Geolocation API
  |-- MapLibre map
  |-- Recommendation cards
  |
  v
FastAPI backend
  |
  |-- Chat / conversation service
  |-- LLM intent extraction
  |-- Context manager
  |-- Destination search service
  |-- Constraint filtering
  |-- Recommendation ranking
  |-- Routing service
  |
  +---------- PostgreSQL + PostGIS
  |             |
  |             +-- Locations
  |             +-- Categories / attributes
  |             +-- Opening hours / data provenance
  |             +-- Feedback
  |
  +---------- OpenAI API
  |
  +---------- Routing provider / pedestrian graph
```

### Request sequence

``` text
Student message + session + optional coordinates
                  |
                  v
        Parse intent with LLM
                  |
                  v
       Validate structured output
                  |
                  v
       Merge conversation context
                  |
                  v
       Query nearby destinations
                  |
                  v
        Apply hard constraints
                  |
                  v
       Rank eligible destinations
                  |
                  v
         Calculate walking route
                  |
                  v
       Return structured response
                  |
                  v
       Render cards, markers, route
```

The backend must remain responsible for validation, filtering, ranking,
and route selection. Never trust raw LLM output as executable
instructions or as verified factual data.

------------------------------------------------------------------------

## 5. AI and recommendation design

### 5.1 Structured intent extraction

Use the LLM to convert a student's message into a validated Pydantic
model.

Example input:

> "I'm hungry, have \$12, and need to be back in 20 minutes. I want
> Asian food."

Example extracted object:

``` json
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

-   `intent`: `find_food`, `find_study_space`, `find_service`, `general`
-   `budget`: optional numeric amount
-   `available_time_minutes`: optional integer
-   `food_preference`: optional list of strings
-   `transportation`: `walking`, `driving`, `cycling`, or `unknown`
-   `open_now`: optional boolean
-   `accessibility_requirements`: optional list
-   `location_reference`: `current_location`, a named place, or
    `unknown`
-   `follow_up_action`: optional refinement to the previous request

Use structured outputs or tool/function calling, then validate the
result with Pydantic. Handle malformed output and API errors gracefully.

### 5.2 Conversation context

Maintain a session-level context so follow-up messages refine the
existing request.

Example:

-   Initial request: "Find food under \$12."
-   Follow-up: "Only Asian food."
-   Follow-up: "Closer to me."

The effective constraints should become budget \<= \$12, Asian food, and
near the latest available location.

Do not let an unrelated new request inherit old constraints. Define and
test rules for when context is retained, replaced, or cleared. For the
first version, session context can be stored in the backend; persistent
user accounts are not required.

### 5.3 Candidate retrieval and hard constraints

Retrieve candidates from PostGIS using the user's coordinates and a
configurable search radius.

Apply hard constraints before ranking:

-   Destination category matches the intent.
-   Destination is reachable within the available time, when route
    estimates are available.
-   Opening status satisfies the request, only when reliable hours data
    exists.
-   Budget satisfies the request, only when price data is sufficiently
    reliable.
-   Required accessibility attributes are present, only when verified.

**Unknown is not the same as true.** If opening hours or price are
unknown, do not claim the destination is open or within budget. Either
exclude it when the constraint is strict or label the information as
unverified.

### 5.4 Explainable ranking algorithm

Start with a deterministic weighted scoring model. Normalize each
component to a consistent range before combining them.

Example:

``` text
score =
    w_distance   * distance_suitability +
    w_budget     * budget_suitability +
    w_preference * preference_match +
    w_quality    * quality_signal
```

Where:

-   `distance_suitability`: closer/reachable destinations score higher.
-   `budget_suitability`: destinations with reliable prices fitting the
    budget score higher.
-   `preference_match`: match with the student's requested category or
    cuisine.
-   `quality_signal`: an optional, sourced quality signal such as a
    verified rating.

Requirements:

-   Hard constraints must be applied before this score.
-   Weights must be configurable, documented, and sum to 1.
-   Missing data must not be treated as a perfect score.
-   Return component scores and short reason codes for transparency.
-   Do not invent ratings, prices, or opening hours.
-   Establish a baseline before tuning weights.

Potential comparison methods:

1.  Distance-only baseline.
2.  Weighted rule-based ranking.
3.  Context-aware hybrid: LLM intent extraction + hard constraints +
    weighted ranking.

Do not claim the hybrid is better until experiments support that
conclusion.

------------------------------------------------------------------------

## 6. Location tracking and maps

### Browser location

Use the browser Geolocation API:

-   `getCurrentPosition()` for a one-time location.
-   `watchPosition()` for continuous updates during active navigation.
-   `clearWatch()` to stop tracking.

Frontend responsibilities:

1.  Ask for permission only when the user requests location-based
    features.
2.  Show a clear location-permission state.
3.  Display a current-location marker.
4.  Update the marker when coordinates change.
5.  Handle denied permission, unavailable location, and timeout.
6.  Provide a manual location/building selection fallback.
7.  Stop watching when navigation ends or the component unmounts.

Do not assume a location update arrives at a fixed interval. Device and
browser behavior varies.

### Map behavior

The map should display:

-   Campus and nearby map area.
-   Current student location.
-   Recommended destinations.
-   Selected destination.
-   Walking route geometry.
-   A way to recenter on the student's location.

Use GeoJSON for route and marker data where appropriate. Keep map state
separate from chat state.

### Routing

For the user-facing MVP, use a routing provider such as OSRM if its
configured profile and data support the desired travel mode. Verify that
returned routes are appropriate for walking; do not assume a default
driving profile is a pedestrian route.

For the academic algorithm comparison, implement A\* and Dijkstra over
the same campus pedestrian graph.

Compare:

-   Route validity.
-   Route length.
-   Execution time.
-   Number of explored nodes.

Use identical graph data and test cases for a fair comparison. If the
graph is disconnected or no path exists, return a clear no-route result
rather than fabricating a path.

------------------------------------------------------------------------

## 7. Data collection and dataset

### Initial dataset

Target at least **30 verified destinations** for the MVP. Start with
SUNY Brockport campus locations and relevant nearby destinations.

Potential categories:

-   Food / dining.
-   Study spaces.
-   Libraries.
-   Campus services.
-   Buildings / landmarks.

For the first release, prioritize food and dining.

### Potential sources

-   SUNY Brockport official website and campus directories.
-   OpenStreetMap and Overpass Turbo.
-   Direct verification of business details where practical.

Useful resources:

-   OpenStreetMap: https://www.openstreetmap.org/
-   Overpass Turbo: https://overpass-turbo.eu/
-   PostGIS: https://postgis.net/
-   MapLibre: https://maplibre.org/
-   OSRM: https://project-osrm.org/

Record provenance for each destination:

-   Source name and source URL, when available.
-   Date collected.
-   Date last verified.
-   Fields that were directly verified.
-   Fields that are missing or uncertain.

Do not scrape websites in violation of their terms. Do not fabricate
dataset records to reach the target count. Clearly label sample or
synthetic data used in development.

### Example location record

``` json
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

The coordinates above are placeholders, not a real destination. Replace
them with verified data.

------------------------------------------------------------------------

## 8. Database design

Use PostgreSQL with PostGIS. Store geographic points using an
appropriate SRID (normally WGS 84 / EPSG:4326). Add a spatial index.

### `locations`

Suggested fields:

  -----------------------------------------------------------------------
  Field                   Type                    Notes
  ----------------------- ----------------------- -----------------------
  `id`                    UUID                    Primary key

  `name`                  VARCHAR                 Display name

  `category`              VARCHAR                 food, library,
                                                  study_space, service,
                                                  etc.

  `description`           TEXT                    Optional description

  `location`              GEOGRAPHY(Point, 4326)  Spatial point

  `price_level`           SMALLINT / nullable     Only when supported by
                                                  source data

  `opening_hours`         JSONB / nullable        Structured or
                                                  source-preserved hours

  `attributes`            JSONB                   Cuisine, amenities,
                                                  accessibility, etc.

  `source_name`           VARCHAR                 Data source

  `source_url`            TEXT                    Optional provenance URL

  `verified_at`           TIMESTAMPTZ / nullable  Last verification

  `created_at`            TIMESTAMPTZ             Creation time

  `updated_at`            TIMESTAMPTZ             Last update
  -----------------------------------------------------------------------

Add a GiST index on the geographic column.

### `recommendation_feedback`

Suggested fields:

-   `id`
-   `session_id` or optional `user_id`
-   `location_id`
-   `feedback` (selected, dismissed, helpful, not_helpful)
-   `created_at`

Avoid collecting personally identifying information unless it is
necessary and explicitly justified.

### Conversation storage

For the MVP, store only the minimum session context needed to support
follow-up requests. Define retention behavior. Do not store continuous
GPS history by default.

------------------------------------------------------------------------

## 9. API design

Use versioned routes under `/api/v1`.

### `POST /api/v1/chat`

Main conversational endpoint.

Example request:

``` json
{
  "message": "I'm hungry and have $12",
  "session_id": "example-session",
  "location": {
    "latitude": 43.2123,
    "longitude": -77.9321
  }
}
```

The coordinates above are illustrative only.

Example response shape:

``` json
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

This is a contract example, not real destination data. Keep API
responses explicit about unknown values.

### Other endpoints

  ----------------------------------------------------------------------------
  Method                  Endpoint                     Purpose
  ----------------------- ---------------------------- -----------------------
  `GET`                   `/api/v1/health`             Health check

  `GET`                   `/api/v1/locations`          List/filter
                                                       destinations

  `GET`                   `/api/v1/locations/nearby`   Find destinations near
                                                       coordinates

  `GET`                   `/api/v1/locations/{id}`     Destination details

  `POST`                  `/api/v1/recommendations`    Rank candidates for
                                                       structured constraints

  `POST`                  `/api/v1/routes`             Calculate route to a
                                                       destination

  `POST`                  `/api/v1/feedback`           Record recommendation
                                                       feedback
  ----------------------------------------------------------------------------

Use Pydantic request and response models. Validate coordinate ranges,
numeric limits, enum values, and request sizes. Do not expose API keys
to the frontend.

------------------------------------------------------------------------

## 10. Frontend requirements

Suggested components:

``` text
frontend/src/
  components/
    Chat/
    Map/
    RecommendationCard/
    LocationPermission/
    NavigationControls/
  pages/
  services/
    api.ts
    geolocation.ts
  hooks/
    useGeolocation.ts
  types/
  App.tsx
```

MVP interface:

-   Chat panel for natural-language requests.
-   Interactive map.
-   Current-location marker.
-   Recommendation cards.
-   Destination details and data-confidence labels.
-   Route display and navigation controls.
-   Loading, empty, permission-denied, and error states.

Keep the UI usable on both desktop and mobile. Do not make the map the
only way to access recommendation details; provide accessible cards/list
content as well.

------------------------------------------------------------------------

## 11. Backend structure

Suggested structure:

``` text
backend/
  app/
    api/
      routes/
        chat.py
        locations.py
        recommendations.py
        routes.py
        feedback.py
    core/
      config.py
      logging.py
    database/
      session.py
    models/
      location.py
      feedback.py
    schemas/
      chat.py
      location.py
      recommendation.py
      route.py
    services/
      llm/
        intent_extractor.py
        prompts.py
      conversation/
        context_manager.py
      locations/
        location_service.py
      recommendation/
        filters.py
        ranker.py
      routing/
        routing_service.py
        astar.py
        dijkstra.py
    main.py
  tests/
    unit/
    integration/
  alembic/
```

Keep business logic out of route handlers. Use dependency injection for
database sessions and external services. Make LLM and routing providers
replaceable so tests can use mocks.

------------------------------------------------------------------------

## 12. Evaluation and research plan

This is an academic AI project. A working chatbot and map are not
enough. Build a test dataset, define ground truth, compare methods, and
report measured results.

### Experiment 1: Intent and constraint extraction

Create at least **100 labeled natural-language test queries** covering:

-   Different intents.
-   Budget expressions.
-   Time limits.
-   Food preferences.
-   Transportation modes.
-   Missing or ambiguous information.
-   Follow-up messages and context changes.

Measure:

-   Intent classification accuracy.
-   Field-level precision, recall, and F1.
-   Exact constraint match rate.
-   Follow-up context retention and update accuracy.

Proposed target: at least 90% intent/constraint extraction accuracy.
This is a target to test, not an achieved result.

### Experiment 2: Recommendation quality

Compare:

1.  Distance-only baseline.
2.  Weighted rule-based ranking.
3.  Context-aware hybrid system.

Create human-labeled relevance judgments for the test queries. Do not
use the system's own recommendations as ground truth.

Measure:

-   Precision@K.
-   NDCG@K.
-   Constraint satisfaction rate.
-   Preference satisfaction rate.
-   Optional human feedback.

Report dataset size, labeling method, scoring method, and limitations.
If there are multiple annotators, document agreement.

### Experiment 3: Pathfinding

Compare A\* and Dijkstra on the same pedestrian graph and test cases.

Measure:

-   Route length.
-   Execution time.
-   Number of explored nodes.
-   Route validity / reachability.

Use repeatable test conditions. Explain the heuristic used by A\* and
why it is admissible for the chosen edge-cost model.

### Experiment 4: Software validation

Test:

-   Invalid and missing coordinates.
-   Geolocation permission denied.
-   Empty search results.
-   Unknown prices and opening hours.
-   No route available.
-   LLM timeout or malformed output.
-   Database unavailable.
-   Follow-up messages that change or remove constraints.

Use unit tests and integration tests. Record test results and known
limitations.

### Suggested initial project targets

These are planned completion criteria, not claims of completed work:

-   30+ real, verified destinations.
-   100+ labeled natural-language test queries.
-   Three recommendation approaches compared.
-   A\* and Dijkstra compared on the same graph.
-   Interactive map with current location, destination markers, and
    route.
-   Automated tests for core backend logic.
-   Documented experiment results and limitations.

------------------------------------------------------------------------

## 13. Development roadmap

Build in small, verifiable milestones. Do not attempt to implement every
feature at once.

### Phase 0 --- Repository and project setup

-   [ ] Create GitHub repository.
-   [ ] Create frontend and backend directories.
-   [ ] Add `.gitignore`, `.env.example`, and README.
-   [ ] Add Docker Compose for local PostgreSQL/PostGIS.
-   [ ] Add basic frontend and FastAPI health endpoint.
-   [ ] Document how to run the project locally.

**Acceptance criteria:** A new developer can clone the repository,
follow the README, start the app, and access the health endpoint.

### Phase 1 --- Map and location

-   [ ] Add MapLibre map.
-   [ ] Display the SUNY Brockport area.
-   [ ] Implement a geolocation hook using `watchPosition`.
-   [ ] Display and update the current-location marker.
-   [ ] Add permission-denied and manual-location fallback states.
-   [ ] Stop geolocation watching when navigation ends.

**Acceptance criteria:** The map displays the user's location after
permission is granted and handles denied permission without crashing.

### Phase 2 --- Destination dataset and database

-   [ ] Collect and verify initial destinations.
-   [ ] Create SQLAlchemy models.
-   [ ] Create Alembic migrations.
-   [ ] Add PostGIS spatial index.
-   [ ] Import destination data.
-   [ ] Implement location list and nearby-search endpoints.
-   [ ] Display database locations as map markers.

**Acceptance criteria:** Nearby search returns real stored destinations
in geographic order and the frontend displays them.

### Phase 3 --- Recommendation baseline

-   [ ] Define Pydantic recommendation schemas.
-   [ ] Implement category and hard-constraint filters.
-   [ ] Implement distance-only baseline.
-   [ ] Implement weighted ranking.
-   [ ] Return scores and reason codes.
-   [ ] Add unit tests for filters and ranking.

**Acceptance criteria:** Structured requests produce deterministic,
explainable rankings from database records.

### Phase 4 --- LLM intent extraction and conversation

-   [ ] Configure OpenAI API through backend environment variables.
-   [ ] Implement structured intent extraction.
-   [ ] Validate model output with Pydantic.
-   [ ] Implement session context management.
-   [ ] Support follow-up refinements.
-   [ ] Handle API errors, ambiguous input, and missing fields.
-   [ ] Add mocked tests that do not require paid API calls.

**Acceptance criteria:** Natural-language requests become validated
structured constraints, and tested follow-ups preserve or update the
correct context.

### Phase 5 --- Routing and map integration

-   [ ] Integrate a walking-capable routing provider.
-   [ ] Display route geometry on the map.
-   [ ] Implement A\* and Dijkstra over a pedestrian graph for
    evaluation.
-   [ ] Compare route algorithms.
-   [ ] Handle unreachable destinations and routing errors.

**Acceptance criteria:** Selecting a recommendation displays a valid
walking route when route data is available; otherwise the UI clearly
reports that no route is available.

### Phase 6 --- Evaluation and finalization

-   [ ] Create 100+ labeled test queries.
-   [ ] Define recommendation relevance labels.
-   [ ] Run intent extraction evaluation.
-   [ ] Compare recommendation approaches.
-   [ ] Compare A\* and Dijkstra.
-   [ ] Run unit and integration tests.
-   [ ] Document results, limitations, and reproducibility steps.
-   [ ] Prepare demo and presentation.

**Acceptance criteria:** The report contains reproducible experiments,
metrics, comparisons, and an honest discussion of limitations.

------------------------------------------------------------------------

## 14. Instructions for the AI coding agent

Use this section as the operating instructions for an AI coding agent
working in this repository.

### General rules

1.  Read this README before making changes.
2.  Inspect the existing repository before creating or replacing files.
3.  Work in small milestones; do not generate the entire application in
    one pass.
4.  Before each milestone, summarize the files you plan to create or
    change.
5.  Implement only the current milestone unless explicitly asked to
    continue.
6.  Follow the architecture and API contracts in this README. If a
    change is necessary, explain why and update the documentation.
7.  Prefer simple, maintainable code over unnecessary abstractions.
8.  Use type hints in Python and strict TypeScript types.
9.  Keep secrets in environment variables. Never commit `.env` files or
    API keys.
10. Never invent real destinations, coordinates, prices, ratings,
    opening hours, or route data.
11. Clearly label mock data and placeholders.
12. Do not claim a feature or test works unless it has actually been run
    and verified.
13. Add or update tests for every meaningful backend behavior.
14. Run relevant tests, linters, and type checks after changes. Report
    failures honestly.
15. Do not silently delete existing work or overwrite configuration
    without explaining the impact.

### AI-specific rules

-   Use the LLM for language understanding and conversational response
    generation.
-   Validate all LLM outputs with Pydantic.
-   Treat LLM output as untrusted input.
-   Do not let the LLM invent or directly determine authoritative
    business facts.
-   Do not let the LLM calculate authoritative distance or routes.
-   Keep recommendation filtering and ranking deterministic and
    testable.
-   Use mocked LLM responses in automated tests.
-   Make prompts and model configuration easy to inspect and version.
-   Log useful diagnostics without logging API keys or unnecessary
    sensitive user data.

### Location and privacy rules

-   Request browser location permission only when needed.
-   Provide a manual location fallback.
-   Do not persist continuous location history by default.
-   Stop geolocation tracking when it is no longer needed.
-   Validate coordinates on the backend.
-   Do not claim GPS accuracy that the device has not provided.

### Required response after each coding task

The agent should report:

1.  What it implemented.
2.  Files created or modified.
3.  Commands/tests run and their actual results.
4.  Any known issues or incomplete work.
5.  The next recommended milestone.

### First task for the coding agent

Start with **Phase 0 only**.

Inspect the repository, then:

1.  Create the monorepo structure.
2.  Initialize a React + TypeScript + Vite frontend.
3.  Initialize a Python + FastAPI backend.
4.  Add a Docker Compose PostgreSQL/PostGIS service.
5.  Add `.env.example` files with placeholder variable names only.
6.  Add a basic `GET /api/v1/health` endpoint.
7.  Update the README with exact local setup and run commands.
8.  Run the available checks and report their results.

Do not implement the LLM, recommendations, GPS, or routing in Phase 0.

------------------------------------------------------------------------

## 15. Environment variables

Create `.env.example` files. Do not commit actual credentials.

Backend example:

``` dotenv
APP_ENV=development
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/brockportai
OPENAI_API_KEY=
OPENAI_MODEL=
CORS_ORIGINS=http://localhost:5173
```

Frontend example:

``` dotenv
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

Only expose non-secret configuration to the frontend. API keys must
remain on the backend.

------------------------------------------------------------------------

## 16. Definition of done

A feature is complete only when:

-   Its behavior matches the documented requirement.
-   Inputs are validated and errors are handled.
-   Relevant tests are added and pass.
-   The frontend has loading, empty, and error states where applicable.
-   No secret or fabricated real-world data is introduced.
-   Documentation is updated.
-   The agent reports what it actually tested.

------------------------------------------------------------------------

## 17. Known risks and limitations

-   OpenStreetMap coverage and pedestrian paths may be incomplete.
-   Business hours and prices can change and may be unavailable.
-   Browser location accuracy varies by device and environment.
-   Indoor navigation is outside the initial scope.
-   Public routing services may have usage limits and no uptime
    guarantee.
-   LLM output can be incorrect; structured validation and deterministic
    checks are required.
-   Recommendation quality depends on the quality of the labeled
    evaluation dataset.
-   A small dataset may not support strong claims about general
    recommendation performance.

The final report should discuss these limitations rather than hiding
them.

------------------------------------------------------------------------

## 18. Project summary

**BrockportAI combines conversational AI, geospatial data,
recommendation algorithms, and route planning to help SUNY Brockport
students find relevant campus and nearby destinations.**

The system should be built around verified data and measurable
algorithms---not around an LLM making unsupported guesses.

**Build order:** reliable map and data first, deterministic
recommendations second, conversational AI third, and experimental
evaluation throughout.
