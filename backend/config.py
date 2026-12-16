"""Environment-driven configuration for the Volga Trip Planner backend.

All paths are resolved relative to this module; no absolute paths or secrets are
hardcoded here. Credentials are read from the environment only.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR: Path = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")
DATA_DIR: Path = BASE_DIR / "data"
STATIC_DIR: Path = BASE_DIR / "static"
IMAGES_DIR: Path = STATIC_DIR / "images"
AUDIO_DIR: Path = STATIC_DIR / "audio"
UPLOADS_DIR: Path = BASE_DIR / "uploads"
UPLOAD_COMMENTS_DIR: Path = UPLOADS_DIR / "comments"


def _resolve_path(value: str) -> Path:
    """Resolve a relative environment path against the backend directory."""
    candidate = Path(value)
    return candidate if candidate.is_absolute() else BASE_DIR / candidate


def _get_int(name: str, default: int) -> int:
    """Read an integer setting, falling back to ``default`` when malformed."""
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _get_float(name: str, default: float) -> float:
    """Read a float setting, falling back to ``default`` when malformed."""
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _get_bool(name: str, default: bool = False) -> bool:
    """Read a boolean setting from the environment."""
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _get_str(name: str, default: str) -> str:
    """Read a non-empty string setting, falling back to ``default``."""
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip()


def _get_path(name: str, default: str) -> Path:
    """Read a path setting resolved against the backend directory."""
    return _resolve_path(_get_str(name, default))


def _get_origins() -> List[str]:
    """Parse a comma-separated CORS origin list."""
    raw = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    return [item.strip() for item in raw.split(",") if item.strip()]


# Flask / HTTP settings.
FLASK_DEBUG: bool = _get_bool("FLASK_DEBUG", False)
CORS_ORIGINS: List[str] = _get_origins()
HOST: str = os.getenv("HOST", "0.0.0.0")
PORT: int = _get_int("PORT", 5000)
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

# Data files.
ATTRACTIONS_CSV: Path = _get_path("ATTRACTIONS_CSV", "data/attractions.csv")
ROUTES_CSV: Path = DATA_DIR / "routes.csv"
CIVILIZATIONS_CSV: Path = DATA_DIR / "civilizations.csv"
REGIONS_DETAIL_CSV: Path = DATA_DIR / "regions_detail.csv"
COMMENTS_CSV: Path = DATA_DIR / "comments.csv"
RATINGS_CSV: Path = DATA_DIR / "ratings.csv"
QA_CSV: Path = DATA_DIR / "df_garden.csv"
RAW_PDFS_DIR: Path = DATA_DIR / "raw_pdfs"
RAW_TXT_DIR: Path = DATA_DIR / "raw_txt"
PROCESSED_DOCUMENTS_PATH: Path = DATA_DIR / "processed_documents.json"
PROCESSING_STATS_PATH: Path = DATA_DIR / "processing_stats.json"

# Swagger UI / OpenAPI documentation.
API_DOCS_ENABLED: bool = _get_bool("API_DOCS_ENABLED", True)
API_DOCS_PATH: str = _get_str("API_DOCS_PATH", "/api/docs")
OPENAPI_PATH: str = _get_str("OPENAPI_PATH", "/api/openapi.json")

# Algorithmic core / OSRM settings.
OSRM_MATRICES_DIR: Path = _get_path("OSRM_MATRICES_DIR", "data/matrices")
OSRM_URL: str = _get_str("OSRM_URL", "http://localhost:5000").rstrip("/")

# Route API: roles, weather, traffic and deviation detection.
APP_ROLE: str = _get_str("APP_ROLE", "researcher").lower()
WEATHER_API_BASE: str = _get_str(
    "WEATHER_API_BASE", "https://api.open-meteo.com/v1/forecast"
)
WEATHER_CACHE_TTL_SEC: int = max(_get_int("WEATHER_CACHE_TTL_SEC", 7200), 0)
WEATHER_RAIN_THRESHOLD: float = _get_float("WEATHER_RAIN_THRESHOLD", 0.6)
TRAFFIC_ENABLED: bool = _get_bool("TRAFFIC_ENABLED", True)
TRAFFIC_WEEKEND_FACTOR: float = _get_float("TRAFFIC_WEEKEND_FACTOR", 0.9)
TRAFFIC_OVERRIDE_TTL_MIN: int = max(_get_int("TRAFFIC_OVERRIDE_TTL_MIN", 60), 0)
TRAFFIC_DEFAULT_FACTOR: float = _get_float("TRAFFIC_DEFAULT_FACTOR", 2.0)
RAIN_OVERRIDE_TTL_MIN: int = max(_get_int("RAIN_OVERRIDE_TTL_MIN", 60), 0)
LATE_ARRIVAL_THRESHOLD_MIN: int = max(
    _get_int("LATE_ARRIVAL_THRESHOLD_MIN", 20), 0
)
AUTO_REPLAN_ENABLED: bool = _get_bool("AUTO_REPLAN_ENABLED", True)

# RAG / ML settings.
GIGACHAT_CREDENTIALS: str = os.getenv("GIGACHAT_CREDENTIALS", "")
GIGACHAT_MODEL: str = os.getenv("GIGACHAT_MODEL", "GigaChat")
GIGACHAT_BASE_URL: str = os.getenv(
    "GIGACHAT_BASE_URL", "https://gigachat.devices.sberbank.ru/api/v1"
)
FAISS_INDEX_PATH: Path = _resolve_path(os.getenv("FAISS_INDEX_PATH", "faiss_index"))
EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "cointegrated/rubert-tiny2")

# Frontend distribution (optional); the backend keeps a root route in both cases.
FRONTEND_DIST_DIR: Path = BASE_DIR.parent / "frontend" / "dist"
FRONTEND_DEV_DIR: Path = BASE_DIR.parent / "frontend"


def ensure_directories() -> None:
    """Create every directory the backend writes to at runtime."""
    for directory in (
        DATA_DIR,
        RAW_PDFS_DIR,
        RAW_TXT_DIR,
        IMAGES_DIR / "attractions",
        IMAGES_DIR / "regions",
        IMAGES_DIR / "civilizations",
        IMAGES_DIR / "routes",
        AUDIO_DIR,
        UPLOAD_COMMENTS_DIR,
        FAISS_INDEX_PATH.parent,
    ):
        directory.mkdir(parents=True, exist_ok=True)


ensure_directories()
