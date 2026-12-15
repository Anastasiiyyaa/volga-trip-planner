"""Region detail endpoint."""

from __future__ import annotations

from typing import Any, Dict

from flask import Blueprint

from api import get_services
from utils.decorators import translate_fields

bp = Blueprint("regions_api", __name__, url_prefix="/api")

TRANSLATED_FIELDS = (
    "description",
    "capital",
    "population",
    "geography",
    "climate",
    "history",
)


@bp.get("/regions/<region_id>")
@translate_fields(*TRANSLATED_FIELDS)
def get_region_detail(region_id: str) -> Dict[str, Any]:
    return get_services().content.get_region(region_id)
