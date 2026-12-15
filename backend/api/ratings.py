"""Answer rating endpoint."""

from __future__ import annotations

from typing import Any, Tuple

from flask import Blueprint, jsonify

from api import get_services, json_body

bp = Blueprint("ratings_api", __name__, url_prefix="/api")

REQUIRED_FIELDS = (
    "question",
    "answer",
    "relevance",
    "accuracy",
    "completeness",
    "clarity",
    "usefulness",
)


@bp.post("/rate-answer")
def rate_answer() -> Any:
    data = json_body()
    if not all(field in data for field in REQUIRED_FIELDS):
        return jsonify({"error": "Missing fields"}), 400
    get_services().ratings.submit(data)
    return jsonify({"status": "ok"})
