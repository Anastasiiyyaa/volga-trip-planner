"""Laboratory endpoints for batch experiments (researcher role only)."""

from __future__ import annotations

import logging
from typing import Any

from flask import Blueprint, jsonify

from api import get_services, json_body
from api.schemas import parse_experiment_request, to_dict
from domain.interfaces import DomainError

logger = logging.getLogger(__name__)

bp = Blueprint("lab_api", __name__, url_prefix="/api/lab")


@bp.post("/experiment")
def run_experiment() -> Any:
    request = parse_experiment_request(json_body())
    try:
        response = get_services().route_optimizer.run_experiment(request)
    except DomainError:
        raise
    except Exception:
        logger.exception("Lab experiment failed")
        return jsonify({"error": "Internal server error"}), 500
    return jsonify(to_dict(response))
