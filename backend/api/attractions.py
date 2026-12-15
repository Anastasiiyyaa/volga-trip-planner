"""Attraction endpoints."""

from __future__ import annotations

from typing import Any, Dict, List

from flask import Blueprint, request

from api import get_services
from utils.decorators import translate_fields

bp = Blueprint("attractions_api", __name__, url_prefix="/api")

TRANSLATED_FIELDS = (
    "name",
    "description",
    "era",
    "price_text",
    "working_hours",
    "contacts",
)


@bp.get("/attractions")
@translate_fields(*TRANSLATED_FIELDS)
def get_attractions() -> List[Dict[str, Any]]:
    return get_services().content.list_attractions(
        region=request.args.get("region"),
        category=request.args.get("category"),
        price=request.args.get("price"),
    )


@bp.get("/attractions/<attr_id>")
@translate_fields(*TRANSLATED_FIELDS, "audio_guide")
def get_attraction(attr_id: str) -> Dict[str, Any]:
    return get_services().content.get_attraction(attr_id)
