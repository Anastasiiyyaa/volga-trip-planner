"""Simple route metrics helper used by smoke tests and experiments."""

from __future__ import annotations

from typing import Any, Dict

from .models import Route
from .problem import Problem


def route_metrics(route: Route, problem: Problem) -> Dict[str, Any]:
    """Return a plain dictionary with the key route metrics."""
    _ = problem  # kept in the signature for future problem-dependent metrics
    return {
        "n_visited": len(route.attraction_ids),
        "total_utility": route.total_utility,
        "total_time_min": route.total_time,
        "total_cost_rub": route.total_cost,
        "total_distance_km": route.total_distance_km,
        "fitness": route.fitness,
        "feasible": route.feasible,
        "violations": list(route.violations),
    }
