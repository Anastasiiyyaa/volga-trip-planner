"""Nearby-attractions endpoint."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from flask import Blueprint

from api import get_services, json_body
from utils.decorators import translate_fields

bp = Blueprint("nearby_api", __name__, url_prefix="/api")


@bp.post("/nearby")
@translate_fields("name", "description")
def get_nearby() -> Any:
    data = json_body()
    lat = data.get("latitude")
    lon = data.get("longitude")
    if lat is None or lon is None:
        return {"error": "Latitude and longitude required"}, 400
    try:
        latitude, longitude = float(lat), float(lon)
    except (TypeError, ValueError):
        return {"error": "Latitude and longitude required"}, 400

    services = get_services()
    return services.geo.nearby(services.content.list_attractions(), latitude, longitude)
