"""Civilization endpoints."""

from __future__ import annotations

from typing import Any, Dict, List

from flask import Blueprint

from api import get_services
from utils.decorators import translate_fields

bp = Blueprint("civilizations_api", __name__, url_prefix="/api")

TRANSLATED_FIELDS = (
    "name",
    "period",
    "description",
    "territory",
    "key_sites",
    "sources",
    "literature",
)


@bp.get("/civilizations")
@translate_fields(*TRANSLATED_FIELDS)
def get_civilizations() -> List[Dict[str, Any]]:
    return get_services().content.list_civilizations()


@bp.get("/civilizations/<civ_id>")
@translate_fields(*TRANSLATED_FIELDS)
def get_civilization(civ_id: str) -> Dict[str, Any]:
    return get_services().content.get_civilization(civ_id)
