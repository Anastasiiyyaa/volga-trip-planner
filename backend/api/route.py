"""Route optimisation HTTP endpoints (optimize / replan / triggers / overrides)."""

from __future__ import annotations

import logging
from typing import Any, Tuple

from flask import Blueprint, jsonify

from api import get_services, json_body
from api.schemas import (
    parse_mark_visited_request,
    parse_replan_request,
    parse_route_request,
    parse_trigger_request,
    to_dict,
)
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


@bp.post("/replan")
def replan_route() -> Any:
    request = parse_replan_request(json_body())
    try:
        response = get_services().route_optimizer.replan(request)
    except DomainError:
        raise
    except Exception:
        logger.exception("Route replanning failed")
        return jsonify({"error": "Internal server error"}), 500
    return jsonify(to_dict(response))


@bp.get("/algorithms")
def list_algorithms() -> Any:
    response = get_services().route_optimizer.algorithms_info()
    return jsonify(to_dict(response))


@bp.post("/mark-visited")
def mark_visited() -> Any:
    request = parse_mark_visited_request(json_body())
    try:
        response = get_services().route_optimizer.mark_visited(request)
    except DomainError:
        raise
    except Exception:
        logger.exception("Mark-visited processing failed")
        return jsonify({"error": "Internal server error"}), 500
    return jsonify(to_dict(response))


@bp.post("/trigger")
def trigger() -> Any:
    request = parse_trigger_request(json_body())
    try:
        response = get_services().route_optimizer.trigger(request)
    except DomainError:
        raise
    except Exception:
        logger.exception("Manual trigger failed")
        return jsonify({"error": "Internal server error"}), 500
    return jsonify(to_dict(response))


@bp.get("/overrides")
def overrides() -> Any:
    response = get_services().route_optimizer.overrides_snapshot()
    return jsonify(to_dict(response))
