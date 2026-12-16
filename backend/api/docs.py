"""OpenAPI 3 specification and Swagger UI integration via Flasgger.

The project keeps request/response schemas as plain dataclasses, so Flasgger
is used as the minimal documentation layer: all paths live in
``api/openapi_paths.py`` (split by domain) and all models live in
``api/openapi_components.py``. Flasgger serves the Swagger UI at
``API_DOCS_PATH`` and the generated OpenAPI JSON at ``OPENAPI_PATH``.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from flasgger import Swagger
from flask import Flask, Response, jsonify, request

import config
from api.openapi_components import build_schemas
from api.openapi_paths import build_paths

logger = logging.getLogger(__name__)

OPENAPI_TITLE = "Volga Trip Planner API"
OPENAPI_VERSION = "1.0.0"
OPENAPI_DESCRIPTION = (
    "API для персонализированной оптимизации туристических маршрутов "
    "по Поволжью: достопримечательности, готовые маршруты, цивилизации, "
    "регионы, комментарии, оценки, аудио, RAG-ответы, а также оптимизация "
    "маршрутов с учётом погоды, пробок и ручных триггеров."
)

DOCS_ALLOWED_ROLES = {"researcher", "dev"}

OPENAPI_TAGS: List[Dict[str, str]] = [
    {"name": "route", "description": "Оптимизация, перестроение и триггеры маршрута."},
    {"name": "lab", "description": "Лабораторные batch-эксперименты с алгоритмами."},
    {"name": "attractions", "description": "Достопримечательности и поиск рядом."},
    {"name": "routes", "description": "Готовые маршруты и генерация тематического маршрута."},
    {"name": "civilizations", "description": "Исторические цивилизации Поволжья."},
    {"name": "regions", "description": "Справочные сведения о регионах."},
    {"name": "comments", "description": "Комментарии пользователей и фотографии."},
    {"name": "ratings", "description": "Оценки качества ответов RAG."},
    {"name": "audio", "description": "Синтез аудиогидов (text-to-speech)."},
    {"name": "rag", "description": "Вопросы к RAG-сервису."},
    {"name": "system", "description": "Служебные эндпоинты состояния сервиса."},
]


def _normalize_path(value: Any, default: str) -> str:
    raw = str(value or "").strip() or default
    if not raw.startswith("/"):
        raw = "/" + raw
    if len(raw) > 1:
        raw = raw.rstrip("/")
    return raw or default


def _docs_path() -> str:
    return _normalize_path(getattr(config, "API_DOCS_PATH", "/api/docs"), "/api/docs")


def _openapi_path() -> str:
    return _normalize_path(
        getattr(config, "OPENAPI_PATH", "/api/openapi.json"), "/api/openapi.json"
    )


def _is_enabled(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def docs_enabled() -> bool:
    """Return whether Swagger UI is allowed by configuration."""
    return _is_enabled(getattr(config, "API_DOCS_ENABLED", True))


def docs_role_allowed() -> bool:
    """Only researcher/dev roles may open Swagger UI in this project."""
    role = str(getattr(config, "APP_ROLE", "dev") or "dev").strip().lower()
    return role in DOCS_ALLOWED_ROLES


def _is_docs_request() -> bool:
    docs_path = _docs_path()
    path = request.path
    return path == docs_path or path.startswith(docs_path + "/")


def _guard_docs() -> Any:
    """Block Swagger UI in production while keeping OpenAPI JSON available."""
    if not _is_docs_request():
        return None
    if not docs_enabled() or not docs_role_allowed():
        logger.info(
            "Swagger UI request blocked: enabled=%s role=%s",
            docs_enabled(),
            getattr(config, "APP_ROLE", "dev"),
        )
        return jsonify({"error": "API documentation is disabled"}), 403
    return None


def build_swagger_config() -> Dict[str, Any]:
    """Build the Flasgger/OpenAPI 3 configuration for the current settings."""
    return {
        "headers": [],
        "specs": [
            {
                "endpoint": "openapi",
                "route": _openapi_path(),
                "title": OPENAPI_TITLE,
                "version": OPENAPI_VERSION,
            }
        ],
        "static_url_path": "/flasgger_static",
        "swagger_ui": True,
        "specs_route": _docs_path(),
        "title": OPENAPI_TITLE,
        "uiversion": 3,
        "openapi": "3.0.3",
        "info": {
            "title": OPENAPI_TITLE,
            "version": OPENAPI_VERSION,
            "description": OPENAPI_DESCRIPTION,
        },
        "paths": build_paths(),
        "definitions": build_schemas(),
    }


def register_openapi(app: Flask) -> None:
    """Register the OpenAPI JSON endpoint and Swagger UI on ``app``."""
    app.before_request(_guard_docs)
    template = {
        "tags": OPENAPI_TAGS,
        "servers": [{"url": "/", "description": "Текущий хост"}],
    }
    Swagger(app, config=build_swagger_config(), template=template, merge=True)
    logger.info(
        "Swagger UI: %s, OpenAPI JSON: %s", _docs_path(), _openapi_path()
    )


__all__ = [
    "OPENAPI_DESCRIPTION",
    "OPENAPI_TAGS",
    "OPENAPI_TITLE",
    "OPENAPI_VERSION",
    "build_swagger_config",
    "docs_enabled",
    "docs_role_allowed",
    "register_openapi",
]
