"""Route optimisation HTTP endpoints (optimize / replan / triggers / overrides)."""

from __future__ import annotations

import logging
from typing import Any, Tuple

from flask import Blueprint, jsonify

from api import get_services, json_body
from api.schemas import parse_route_request, to_dict
from domain.interfaces import DomainError

logger = logging.getLogger(__name__)

bp = Blueprint("route_api", __name__, url_prefix="/api/route")


@bp.post("/optimize")
def optimize_route() -> Any:
    request = parse_route_request(json_body())
    try:
        response = get_services().route_optimizer.optimize(request)
    except DomainError:
        raise
    except Exception:
        logger.exception("Route optimization failed")
        return jsonify({"error": "Internal server error"}), 500
    return jsonify(to_dict(response))
