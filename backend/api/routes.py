"""Ready-made route endpoints."""

from __future__ import annotations

from typing import Any, Dict, List

from flask import Blueprint, request

from api import get_services
from utils.decorators import translate_fields

bp = Blueprint("routes_api", __name__, url_prefix="/api")

TRANSLATED_FIELDS = (
    "name",
    "description",
    "duration_text",
    "distance",
    "difficulty",
    "transport",
    "points",
    "audio_guide",
)


@bp.get("/routes")
@translate_fields(*TRANSLATED_FIELDS)
def get_routes() -> List[Dict[str, Any]]:
    return get_services().content.list_routes(
        region=request.args.get("region"),
        route_type=request.args.get("type"),
    )


@bp.get("/routes/<route_id>")
@translate_fields(*TRANSLATED_FIELDS)
def get_route(route_id: str) -> Dict[str, Any]:
    return get_services().content.get_route(route_id)
