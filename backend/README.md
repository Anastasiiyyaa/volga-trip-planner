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
- `scripts/build_faiss_index.py` — CLI for rebuilding the index.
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
