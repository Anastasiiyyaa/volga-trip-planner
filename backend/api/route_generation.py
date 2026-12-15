"""Personalised route generation endpoint."""

from __future__ import annotations

from typing import Any, Dict

from flask import Blueprint

from api import get_services, json_body
from utils.decorators import translate_fields

bp = Blueprint("route_generation_api", __name__, url_prefix="/api")


@bp.post("/generate-route")
@translate_fields("name", "description", "points.name", "points.description")
def generate_route() -> Any:
    data = json_body()
    region = data.get("region")
    route_type = data.get("type")
    duration = data.get("duration")
    if not all([region, route_type, duration]):
        return {"error": "Missing parameters"}, 400
    return get_services().route_generation.generate(
        str(region), str(route_type), str(duration)
    )
