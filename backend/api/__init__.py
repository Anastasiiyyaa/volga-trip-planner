"""HTTP blueprint registration and shared request helpers."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Dict, Optional, Tuple, cast

from flask import Flask, Response, current_app, jsonify, request

from domain.interfaces import DomainError

if TYPE_CHECKING:  # pragma: no cover - avoids a circular import at runtime
    from services import ServiceContainer

logger = logging.getLogger(__name__)


def get_services() -> "ServiceContainer":
    """Return the service container injected by ``create_app``."""
    return cast("ServiceContainer", current_app.extensions["services"])


def get_rag() -> Optional[Any]:
    """Return the RAG client injected by ``create_app`` (may be ``None``)."""
    return current_app.extensions.get("rag")


def json_body() -> Dict[str, Any]:
    """Return the request JSON object, or an empty dict for invalid bodies."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _handle_domain_error(error: DomainError) -> Tuple[Response, int]:
    """Translate domain errors into the reference JSON error contract."""
    logger.info("Domain error (%d): %s", error.status_code, error)
    payload: Dict[str, Any] = {"error": str(error)}
    extra = getattr(error, "extra", None)
    if isinstance(extra, dict):
        payload.update(extra)
    return jsonify(payload), error.status_code


def register_blueprints(app: Flask) -> None:
    """Register every API and static blueprint plus the domain error handler."""
    from api.audio import bp as audio_bp
    from api.attractions import bp as attractions_bp
    from api.civilizations import bp as civilizations_bp
    from api.comments import bp as comments_bp
    from api.lab import bp as lab_bp
    from api.nearby import bp as nearby_bp
    from api.question import bp as question_bp
    from api.ratings import bp as ratings_bp
    from api.regions import bp as regions_bp
    from api.route import bp as route_bp
    from api.route_generation import bp as route_generation_bp
    from api.routes import bp as routes_bp
    from api.static_files import bp as static_files_bp

    for blueprint in (
        attractions_bp,
        routes_bp,
        civilizations_bp,
        regions_bp,
        comments_bp,
        ratings_bp,
        audio_bp,
        nearby_bp,
        question_bp,
        route_generation_bp,
        route_bp,
        lab_bp,
        static_files_bp,
    ):
        app.register_blueprint(blueprint)
    app.register_error_handler(DomainError, _handle_domain_error)


__all__ = ["get_rag", "get_services", "json_body", "register_blueprints"]
