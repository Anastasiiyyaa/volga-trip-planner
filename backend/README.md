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
  `core/algorithms/` currently exposes only `Optimizer`, `BaseOptimizer` and an
  empty `ALGORITHMS` registry.
- `scripts/build_faiss_index.py` — CLI for rebuilding the index.
- `scripts/build_osrm_matrices.py` — CLI for building OSRM matrices via an
  already running OSRM server.
- `scripts/check_core.py` — manual smoke test for `core/`.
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

Build or replace matrices using a separately started OSRM server (the script
only sends HTTP requests; it never starts Docker or OSRM):

```bash
py -3 scripts/build_osrm_matrices.py --force
```

Algorithm implementations (SA, GA, GRASP, ABC, 2-opt, hybrids) are left for the
next stage; `core/algorithms/__init__.py` contains only the interface and an
empty registry.
