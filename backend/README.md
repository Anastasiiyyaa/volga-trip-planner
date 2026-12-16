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
  `core/algorithms/` exposes `Optimizer`, `BaseOptimizer`, `GreedyAlgorithm`
  (`greedy`), `RandomSearch` (`random_search`), the `ALGORITHMS` registry and
  `get_algorithm(name)`.
- `scripts/build_faiss_index.py` — CLI for rebuilding the index.
- `scripts/build_osrm_matrices.py` — CLI for building OSRM matrices via an
  already running OSRM server.
- `scripts/check_core.py` — manual smoke test for `core/` (naive route).
- `scripts/check_algos.py` — demo comparing `greedy` and `random_search` on
  several user profiles.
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
