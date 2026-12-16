# Volga Trip Planner — backend

Clean-architecture Flask backend. The HTTP contract mirrors the original
`turizm_web` backend: same URLs, methods, status codes and JSON shapes.

## Layout

- `app.py` — `create_app()` factory only (config, CORS, DI, blueprints, static routes).
- `api/` — HTTP blueprints: validation and service calls only.
- `services/` — business logic (translation cache, audio, geo, comments, ratings,
  route generation, content access, lazy RAG client). No Flask imports.
- `repositories/` — CSV readers/writers and lazy FAISS loader. No Flask imports.
- `domain/` — dataclasses, protocols, errors and route vocabularies.
- `rag/` — offline data processor, stats helper, indexer and prompt formatting.
- `core/` — isolated algorithmic core (stdlib only, optional numpy for `.npy`):
  data loaders, `TravelGraph` (OSRM matrices or Haversine fallback), utility,
  objective, constraints, route evaluator, problem factory and metrics.
  `core/traffic.py` adds `TrafficModel` (Kazan zones + hour/weekday factors),
  `TrafficOverrides` (in-memory rain/traffic triggers with TTL) and
  `apply_traffic` (returns a copy of the graph with scaled durations and
  unchanged distances). `core/algorithms/` exposes `Optimizer`, `BaseOptimizer`,
  `GreedyAlgorithm` (`greedy`), `RandomSearch` (`random_search`), the
  `ALGORITHMS` registry and `get_algorithm(name)`.
- `services/weather_service.py` — `WeatherService`: manual override → in-memory
  cache → Open-Meteo forecast, returning `clear | rain | unknown`.
- `services/route_optimization_service.py` — application service for the Stage C
  route/lab API (optimize, replan, algorithms, experiment, mark-visited,
  trigger, overrides snapshot). No Flask imports.
- `api/schemas.py` — request parsing/validation and response dataclasses for
  `/api/route/*` and `/api/lab/experiment`. `api/route.py` and `api/lab.py` are
  thin blueprints.
- `api/docs.py` — Flasgger/OpenAPI 3.0.3 setup: Swagger UI at `/api/docs`,
  spec JSON at `/api/openapi.json`, role/toggle guard (`before_request`).
  Path definitions live in `api/openapi_route.py`, `api/openapi_lab.py`,
  `api/openapi_legacy.py` (aggregated by `api/openapi_paths.py`), and
  `components.schemas` models in `api/openapi_components.py`.
- `scripts/build_faiss_index.py` — CLI for rebuilding the index.
- `scripts/build_osrm_matrices.py` — CLI for building OSRM matrices via an
  already running OSRM server.
- `scripts/check_core.py` — manual smoke test for `core/` (naive route).
- `scripts/check_algos.py` — demo comparing `greedy` and `random_search` on
  several user profiles.
- `scripts/test_api.py` — integration checks 1–16 for the Stage C HTTP API and
  Swagger/OpenAPI (`PASS/FAIL` table, exit code 0 only when all checks pass).
- `data/`, `static/images`, `static/audio`, `uploads/comments`, `faiss_index/` —
  copied assets. `notebooks/rag.ipynb` is research-only and never imported.

## Running

From this directory with Python 3.9+ and the pinned dependencies installed:

```bash
py -3 -m pip install -r requirements.txt
py -3 app.py
```

Copy `.env.example` to `.env` and fill in `GIGACHAT_CREDENTIALS` to enable LLM
answers; without credentials the RAG service uses its QA-document fallback.
The application still starts if RAG or optional ML packages are unavailable.

Rebuild the FAISS index with:

```bash
py -3 scripts/build_faiss_index.py
```

## Algorithmic core

The isolated library lives in `core/` and can be called as a black box later.
Relevant environment variables (see `.env.example`):

- `OSRM_MATRICES_DIR` — folder with `distance.npy`, `duration.npy` and
  `meta.json` (default `data/matrices`). A legacy
  `osrm_matrix_*.{dist,time,meta}.json` cache is also supported. If the folder
  is empty or the files are missing, `TravelGraph` logs a warning and falls
  back to Haversine (car 60 km/h, foot 5 km/h).
- `ATTRACTIONS_CSV` — source CSV (default `data/attractions.csv`).
- `OSRM_URL` — base URL of a running OSRM server (default
  `http://localhost:5000`); used only by `scripts/build_osrm_matrices.py`.

Smoke test (uses the committed OSRM matrices from `data/matrices` by default):

```bash
py -3 scripts/check_core.py
py -3 scripts/check_core.py --no-osrm
```

Algorithm demo (`greedy` vs `random_search` across five profiles: `balanced_tourist`,
`budget_tourist`, `express_tourist`, `rainy_family` and the extra short centre
profile `foot_center`):

```bash
py -3 scripts/check_algos.py                 # OSRM matrices from OSRM_MATRICES_DIR
py -3 scripts/check_algos.py --no-osrm       # force Haversine fallback
py -3 scripts/check_algos.py --k-random 100  # random_search attempts (default 200)
# also supports --csv PATH and --matrices-dir PATH
```

The script first prints detailed Russian explanations for every profile and
route (objects with names, categories, prices, visit durations, distances and
travel times between consecutive stops). Then it prints a summary table
(`profile | algorithm | seed | n_visited | fitness | feasible | time_min |
time_ratio | cost_rub | distance_km | elapsed_sec | route_ids`), lists
non-feasible routes with their violations, shows the per-profile winner with the
fitness delta, average fitness, per-algorithm aggregates (`feasibility_rate`,
`avg_n_visited`, `avg_fitness`, `avg_time_ratio` over feasible routes),
pairwise Jaccard similarity of the greedy routes and a short plain-text
conclusion. For `random_search` the seed is `BASE_SEED + hash(profile_name)`
(stable 32-bit MD5-based hash), and the random subset size is capped by
`max(1, int(time_limit / 60))` in addition to 10 objects. Expected with the
committed OSRM matrices (`BASE_SEED=42`, `k=200`): every greedy route is
feasible (`5/5`), greedy wins on average by a wide margin (average fitness
about `-0.1874` vs `-535.37` for random_search) and in 4 of 5 profiles
(`random_search` may edge out greedy on a short feasible 3-stop route for
`balanced_tourist` and is feasible on 1 of 5 profiles), and the minimum Jaccard
is `0.4444` (below `0.8`, so personalisation is visible). `budget_tourist` stays
within 1000 RUB, `express_tourist` within 240 minutes, and `rainy_family`
contains no `family_friendly=0` objects. With `--no-osrm` numbers differ
(greedy `5/5`, average fitness `-0.1891` vs `-286.25`, random_search feasible on
`2/5`, minimum Jaccard `0.4167`). The script exits with code 0 unless an
exception occurs.

Registry usage:

```python
from core.algorithms import get_algorithm

solution = get_algorithm("greedy")(seed=42).solve(problem)
```

Build or replace matrices using a separately started OSRM server (the script
only sends HTTP requests; it never starts Docker or OSRM):

```bash
py -3 scripts/build_osrm_matrices.py --force
```

`greedy` and `random_search` are implemented as the working baseline and
comparison baseline. SA, GA, GRASP, ABC, 2-opt and hybrid algorithms are left
for the next stage.

## Route API (Stage C)

Stage C environment variables (also documented in `.env.example`):

| Variable | Meaning | Default |
| --- | --- | --- |
| `APP_ROLE` | `researcher` enables `/api/lab/experiment`; otherwise `tourist` | `researcher` |
| `WEATHER_API_BASE` | Open-Meteo forecast endpoint | `https://api.open-meteo.com/v1/forecast` |
| `WEATHER_CACHE_TTL_SEC` | weather cache TTL, seconds | `7200` |
| `WEATHER_RAIN_THRESHOLD` | precipitation probability (0..1) counted as rain | `0.6` |
| `TRAFFIC_ENABLED` | default traffic accounting | `true` |
| `TRAFFIC_WEEKEND_FACTOR` | extra multiplier for weekend hour factors | `0.9` |
| `TRAFFIC_OVERRIDE_TTL_MIN` | default TTL for traffic triggers/`force_traffic` | `60` |
| `TRAFFIC_DEFAULT_FACTOR` | default manual traffic multiplier | `2.0` |
| `RAIN_OVERRIDE_TTL_MIN` | default TTL for rain triggers/`force_rain` | `60` |
| `LATE_ARRIVAL_THRESHOLD_MIN` | allowed lateness before replanning | `20` |
| `AUTO_REPLAN_ENABLED` | allow `mark-visited` to replan when late | `true` |

Endpoints (blueprints `/api/route` and `/api/lab`):

| Method and path | Behaviour |
| --- | --- |
| `POST /api/route/optimize` | Build a route from a profile with weather and traffic. |
| `POST /api/route/replan` | Rebuild from `current_position`, excluding `visited_ids`. |
| `GET /api/route/algorithms` | Registered algorithms with descriptions and params. |
| `POST /api/route/mark-visited` | Record an arrival; replan when lateness exceeds the threshold. |
| `POST /api/route/trigger` | Manual `rain`/`traffic`/`late` trigger; never replans by itself. |
| `GET /api/route/overrides` | Snapshot of active manual rain/traffic overrides. |
| `POST /api/lab/experiment` | Batch runs per algorithm × seed (role `researcher`, ≤ 50 runs). |

Error contract: `400` validation errors, `422` unknown algorithm (body carries
`available` and `available_algorithms`), `403` for `/api/lab/experiment` when
`APP_ROLE != researcher`, `500` for unexpected errors (logged).

### Request/response examples

`POST /api/route/optimize`:

```bash
curl -s -X POST http://localhost:5000/api/route/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "budget": 5000, "time_limit": 480, "mode": "balanced", "transport": "car",
    "start_point": [55.7963, 49.1088], "start_time": 540, "start_weekday": 0,
    "current_season": "s", "preferences": {"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
    "weather_override": "clear", "seed": 42
  }'
```

Response fields (shortened; `route` entries contain `attraction_id`, `name`,
`arrival_time` in minutes from trip start, `arrival_clock`, `visit_duration_min`,
`cost_rub`, `leg_distance_km`, `leg_duration_min`,
`leg_duration_effective_min`, `S_effective`, `category`, `region`):

```json
{
  "route": [{"attraction_id": 124, "arrival_time": 0, "arrival_clock": "09:00", "leg_duration_min": 0.0596, "leg_duration_effective_min": 0.1394}],
  "n_visited": 9, "total_time_min": 450.24, "total_time_limit_min": 480,
  "total_cost_rub": 480.0, "total_budget_rub": 5000.0, "total_distance_km": 10.73,
  "feasible": true, "violations": [], "fitness": -0.2271,
  "algorithm": "greedy", "elapsed_sec": 0.004, "iterations": 9,
  "weather": "clear", "traffic_applied": true,
  "replan_triggered": false, "replan_reason": null,
  "overrides_active": {"rain": false, "traffic_factor": null},
  "meta": {"algorithm": "greedy", "elapsed_sec": 0.004, "iterations": 9,
           "n_visited": 9, "seed": 42, "traffic_enabled": true,
           "traffic_multiplier": 2.34, "weather": "clear"}
}
```

Optimize flags: `force_rain=true` requires `start_point` (`400` otherwise) and
sets a rain override at `start_point` for `rain_ttl_min`; `force_traffic=true`
likewise requires `start_point` and sets a traffic override with
`traffic_factor`/`traffic_ttl_min`; `traffic_override` is a uniform debug
multiplier for all edges; `traffic_enabled=false` disables both the model and
overrides (if any override is active or `traffic_override` is passed, `meta`
includes `traffic_override_disabled: true`); `weather_override` is
`clear | rain | unknown` and bypasses Open-Meteo. `budget=0` keeps only free
objects; a tiny `time_limit` returns `200` with an empty feasible route.

`POST /api/route/replan` takes the same profile fields plus `current_position`,
`visited_ids` and optional `replan_reason`:

```bash
curl -s -X POST http://localhost:5000/api/route/replan \
  -H "Content-Type: application/json" \
  -d '{
    "budget": 5000, "time_limit": 480, "start_point": [55.7963, 49.1088],
    "current_season": "s", "weather_override": "clear", "seed": 42,
    "current_position": [55.799444, 49.104167],
    "visited_ids": [124, 132], "replan_reason": "manual"
  }'
```

`replan_triggered` becomes `true`, `replan_reason` is `manual` (or
`time_deviation` when called from `mark-visited`), visited ids are excluded,
the first leg is Haversine from `current_position`, and `meta` gains `replan`,
`visited_ids`, `current_position`, `replan_reason`. Missing `current_position`
returns `400`.

`GET /api/route/algorithms` returns descriptions for `greedy` and
`random_search` with their parameters:

```bash
curl -s http://localhost:5000/api/route/algorithms
```

`POST /api/route/mark-visited` compares `actual_arrival_time_min` with the
planned `arrival_time` of `attraction_id` in the last plan
(`deviation_min = actual - planned`). It replans only when
`deviation_min > LATE_ARRIVAL_THRESHOLD_MIN`, `replan_if_late=true`,
`AUTO_REPLAN_ENABLED=true`, `base_request` is present and there is an active
plan; `current_position` is then required (`400` otherwise). Early arrival
(negative deviation) never replans; without an active plan the response has
`replan_reason: "no_plan"` and `route: null`. Unknown `attraction_id` or
negative time returns `400`.

```bash
curl -s -X POST http://localhost:5000/api/route/mark-visited \
  -H "Content-Type: application/json" \
  -d '{
    "attraction_id": 124, "actual_arrival_time_min": 25,
    "current_position": [55.799444, 49.104167], "replan_if_late": true,
    "base_request": {
      "budget": 5000, "time_limit": 480, "start_point": [55.7963, 49.1088],
      "current_season": "s", "weather_override": "clear", "seed": 42
    }
  }'
```

Response without replanning: `{"visited_ids": [124], "deviation_min": 5,
"replan_triggered": false, "replan_reason": null, "route": null}`. With
`+25` minutes: `deviation_min: 25`, `replan_triggered: true`,
`replan_reason: "time_deviation"` and a full `RouteResponse` in `route`.

`POST /api/route/trigger` only stores an override (and logs `late`); it never
replans the route. Repeated triggers at the same rounded point overwrite
factor/TTL. Response: `{"kind": ..., "expires_at": <unix time>,
"overrides_active": {"rain": bool, "traffic_factor": number|null}}`.

```bash
curl -s -X POST http://localhost:5000/api/route/trigger \
  -H "Content-Type: application/json" \
  -d '{"kind": "rain", "position": [55.7963, 49.1088], "ttl_min": 60}'

curl -s -X POST http://localhost:5000/api/route/trigger \
  -H "Content-Type: application/json" \
  -d '{"kind": "traffic", "position": [55.7963, 49.1088], "factor": 2.0, "ttl_min": 60}'

curl -s -X POST http://localhost:5000/api/route/trigger \
  -H "Content-Type: application/json" \
  -d '{"kind": "late", "position": [55.7963, 49.1088], "ttl_min": 30, "session_id": "demo"}'
```

`GET /api/route/overrides`:

```bash
curl -s http://localhost:5000/api/route/overrides
# {"rain_points": [[55.796, 49.109]], "traffic_points": [[55.796, 49.109, 2.0]]}
```

`POST /api/lab/experiment` requires `APP_ROLE=researcher` (otherwise `403`),
a non-empty list of known algorithms (`422` with available names otherwise)
and at most 50 runs (`400` otherwise). When `seeds` is omitted, seeds are
`base.seed + 0..runs-1`; runs are sequential and do not overwrite the active
plan. `results` holds one entry per algorithm × seed (`algorithm`, `seed`,
`fitness`, `feasible`, `n_visited`, `elapsed_sec`, `iterations`), `summary`
holds per-algorithm aggregates (`mean_fitness`, `std_fitness`, `best_fitness`,
`mean_n_visited`, `mean_elapsed_sec`, `feasibility_rate`):

```bash
curl -s -X POST http://localhost:5000/api/lab/experiment \
  -H "Content-Type: application/json" \
  -d '{
    "base": {
      "budget": 5000, "time_limit": 480, "start_point": [55.7963, 49.1088],
      "current_season": "s", "weather_override": "clear", "seed": 42
    },
    "algorithms": ["greedy", "random_search"], "runs": 2
  }'
```

### Weather semantics

`WeatherService` resolves the status in priority order: (1) manual rain
override in `TrafficOverrides` (`rain` trigger or `force_rain=true`) → `rain`;
(2) in-memory cache keyed by `(round(lat, 3), round(lon, 3))` with TTL
`WEATHER_CACHE_TTL_SEC` (successful `clear`/`rain` results are cached, so
Open-Meteo is not called per request); (3) Open-Meteo via stdlib
`urllib.request` (no `requests`): hourly `precipitation_probability` for the
upcoming ~2 hours, `rain` if the maximum probability ≥
`WEATHER_RAIN_THRESHOLD * 100%`, otherwise `clear`. Network or parsing errors
are logged as a warning and return `unknown` without caching; `unknown` is
treated as `clear` by `UtilityCalculator` (`K_weather = 1.0`). Open objects
lose utility in rain, indoor objects do not.

### Traffic semantics

Traffic is a multiplier on travel **time**; physical distances never change
(TDVRP-style time-dependent speeds rather than edge lengths). `TrafficModel`
uses Kazan zones (centre 1.3, residential 1.1, highway corridor 1.2, default
1.0) and weekday hour factors (07–09: 1.8, 10–16: 1.1, 17–19: 1.9, 20–21: 1.0,
night: 0.8); weekends use their own hour factors multiplied by
`TRAFFIC_WEEKEND_FACTOR` (0.9). An edge multiplier is
`max(model(from, to), override(from), override(to))`. For this MVP every edge
uses the same start hour (`start_time // 60`); travel time is not accumulated
along the route (see the comment in `apply_traffic`).

- `traffic_enabled=false` (request or `TRAFFIC_ENABLED=false`) ignores both the
  model and overrides, so effective leg durations equal the base ones; active
  overrides or `traffic_override` then set `meta.traffic_override_disabled=true`.
- `traffic_override` is a uniform debug multiplier for all edges (ignored when
  traffic is disabled).
- `force_traffic=true` requires `start_point` (`400` otherwise) and sets an
  override at `start_point` using `traffic_factor` and `traffic_ttl_min`.
- Overrides live **in process memory only** (not in a database; Redis or a DB
  table would be the production replacement) in `TrafficOverrides`: key
  `(kind, round(lat, 3), round(lon, 3))`, so rain and traffic coexist at the
  same point. TTL uses `time.monotonic()` and expired entries are swept on
  access/`snapshot`; `ttl_min: 0` expires immediately. Active entries are
  exposed by `GET /api/route/overrides`.

### API checks (`test_api.py`)

```bash
cd backend
python scripts/test_api.py                                   # Flask test client, no server/internet
python scripts/test_api.py --base-url http://127.0.0.1:5000  # same checks against a running server
```

In the default mode the script builds the app with `create_app()`, stubs
`_fetch_open_meteo` with deterministic clear weather and clears overrides/cache
itself. With `--base-url` it talks HTTP via `urllib`; overrides are reset by
`ttl_min: 0` triggers, and checks that need internals (role `tourist`,
`no_plan`, weather network failure) run only in test-client mode. Profiles pass
`weather_override` so results do not depend on the network.

The 16 checks are: (1) optimize on five profiles and `RouteResponse`/`meta`
fields; (2) `/algorithms`, `400/422`, `budget=0`, `time_limit=1`,
`unknown weather = clear` and network failure → `unknown`; (3) `force_rain`
and `clear/rain` comparison via `K_weather`; (4) core morning > lunch time and
`traffic_enabled=false` baseline; (5) replan excluding visited and first leg
from `current_position`; (6) lab experiment, summary, errors and role; (7–9)
`mark-visited`: `+5` no replan, `+25` → `time_deviation`,
`replan_if_late=false`, early arrival, `no_plan`, `400`; (10) rain trigger
without auto-replan; (11) `traffic`/`late` triggers and `traffic_enabled=false`;
(12) `/overrides` snapshot and TTL=0; (13) unit check of `TrafficOverrides`
without Flask; (14) `/api/docs` returns `200 text/html` and
`/api/openapi.json` is valid JSON with `info.title = Volga Trip Planner API`,
all 7 new and 14 legacy paths, correct methods/`200` responses and required
`components.schemas`; (15) spec validation with `openapi-spec-validator`
(warning and skip if the package is not installed); (16) with
`APP_ROLE=tourist` and with `API_DOCS_ENABLED=false` `/api/docs` returns
`403`/`404` while `/api/openapi.json` stays `200` (in-process mode). A
`№ | Проверка | Статус | Время | Детали` table and
`Итого: 16/16 проверок пройдено, FAIL: 0` summary are printed; the script exits
with code `0` only when every check passes.

## Swagger UI / OpenAPI (Stage C.2)

- Swagger UI: <http://localhost:5000/api/docs>
- OpenAPI JSON: <http://localhost:5000/api/openapi.json>

**Tool choice.** `api/schemas.py` keeps plain dataclasses with custom parsers,
so moving to Pydantic/spectree or Marshmallow/flask-smorest would require
refactoring blueprints and contracts. Instead, **Flasgger 0.9.7.1** is used as
the minimal documentation layer with OpenAPI 3.0.3 (`api/docs.py`). Paths and
models are plain Python dicts in `api/openapi_*.py`; existing routes and
validation are untouched. Spec schemas with `$ref` are converted by Flasgger
from config `definitions` into `components.schemas`; the UI is served with
`uiversion=3`.

**Environment variables** (also in `.env.example`):

| Variable | Meaning | Default |
| --- | --- | --- |
| `API_DOCS_ENABLED` | toggles Swagger UI (`/api/docs`); OpenAPI JSON stays available | `true` |
| `API_DOCS_PATH` | Swagger UI path | `/api/docs` |
| `OPENAPI_PATH` | OpenAPI JSON path | `/api/openapi.json` |

**Access guard.** Swagger UI is allowed only when `APP_ROLE` is `researcher`
(the default) or `dev`; otherwise (e.g. `APP_ROLE=tourist`) or when
`API_DOCS_ENABLED=false`, the `before_request` hook returns `403`
`{"error": "API documentation is disabled"}` for `/api/docs` and `/api/docs/*`.
`GET /api/openapi.json` is always available (no secrets or local URLs in the
examples) so SDK generation still works in production.

**Tags in the UI:** `route` (optimize, replan, algorithms, mark-visited,
trigger, overrides), `lab` (experiment), `attractions` (attractions list/detail
and nearby), `routes` (routes list/detail and generate-route), `civilizations`,
`regions`, `comments`, `ratings`, `audio`, `rag` (question), `system` (status).
All endpoints include summary, description, parameters/body, request examples
and response codes with `ErrorResponse`; all models are registered in
`components.schemas`: `RouteRequest`, `ReplanRequest`, `MarkVisitedRequest`,
`MarkVisitedResponse`, `TriggerRequest`, `TriggerResponse`,
`OverridesResponse`, `RoutePoint`, `RouteResponse`, `AlgorithmInfo`,
`AlgorithmsResponse`, `ExperimentRequest`, `ExperimentResponse`, `Attraction`,
`Route`, `Civilization`, `Region`, `Comment`, `RatingRequest`,
`ErrorResponse` plus auxiliary schemas.

**Try optimize from the UI:** open `/api/docs` → tag **route** →
`POST /api/route/optimize` → **Try it out**. The prefilled body is the
balanced profile with `"algorithm": "greedy"` and `"seed": 42`; press
**Execute** to get `200` with `RouteResponse` (`route`, `fitness`, `feasible`,
`meta`). Change `"budget": -1` to see `400`, or `"algorithm": "nope"` to see
`422` with `available`/`available_algorithms`.

**Disable in production:**

```bash
APP_ROLE=tourist        # or
API_DOCS_ENABLED=false
```
