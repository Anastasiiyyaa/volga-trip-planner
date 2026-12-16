"""OpenAPI 3 path definitions for all Volga Trip Planner HTTP endpoints.

Paths are grouped by domain and aggregated by :func:`build_paths`.
"""

from __future__ import annotations

from typing import Any, Dict

from api.openapi_lab import LAB_PATHS
from api.openapi_legacy import LEGACY_PATHS
from api.openapi_route import ROUTE_PATHS


def build_paths() -> Dict[str, Dict[str, Any]]:
    """Return all documented OpenAPI paths."""
    paths: Dict[str, Dict[str, Any]] = {}
    paths.update(ROUTE_PATHS)
    paths.update(LAB_PATHS)
    paths.update(LEGACY_PATHS)
    return paths


__all__ = ["build_paths"]
