"""Deterministic greedy heuristic for building a feasible route."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Set

from ..models import Solution
from ..problem import Problem
from .base import BaseOptimizer

EPSILON = 1e-9


class GreedyAlgorithm(BaseOptimizer):
    """Repeatedly adds the best feasible candidate by utility per minute.

    For each unvisited attraction ``v`` the score is
    ``S_effective(v) / max(duration(current, v) + s_duration(v), 1.0)``.
    Candidates violating accessibility, family-friendliness, working hours,
    time limit or budget are skipped for the current state.
    """

    name = "greedy"

    def __init__(self, seed: int = 42) -> None:
        super().__init__(seed)
        # The heuristic is deterministic; seed is kept for interface parity.

    def solve(self, problem: Problem) -> Solution:
        started_at = time.perf_counter()
        profile = problem.profile
        graph = problem.graph
        utility = problem.utility
        objective = problem.objective

        time_limit = max(float(profile.time_limit or 0.0), 0.0)
        budget = max(float(profile.budget or 0.0), 0.0)
        start_clock = float(
            540 if profile.start_time is None else profile.start_time
        )
        start_weekday = int(profile.start_weekday or 0) % 7
        strict_hours = bool(getattr(problem.checker, "strict_hours", False))

        current_index: Optional[int] = problem.start_index()
        visited_indices: Set[int] = set()
        route_ids: List[int] = []
        total_time = 0.0
        total_cost = 0.0

        while True:
            best_index: Optional[int] = None
            best_score = 0.0
            best_cost_minutes = 0.0

            for index, attraction in enumerate(problem.attractions):
                if index in visited_indices:
                    continue
                if attraction.accessibility < profile.accessibility_min:
                    continue
                if profile.with_children and not attraction.family_friendly:
                    continue
                if strict_hours and attraction.working_hours.unknown:
                    continue

                travel = (
                    graph.duration(current_index, index)
                    if current_index is not None
                    else 0.0
                )
                visit = objective.s_duration(index)
                cost_minutes = travel + visit

                # Hard limits: never add a vertex that breaks time or budget.
                if total_time + cost_minutes > time_limit + EPSILON:
                    continue
                if total_cost + float(attraction.price_rub) > budget + EPSILON:
                    continue

                # Working hours are checked sequentially at the arrival time.
                arrival = start_clock + total_time + travel
                weekday = (start_weekday + int(arrival // 1440)) % 7
                minute_of_day = int(arrival % 1440)
                if not attraction.working_hours.is_open(
                    weekday,
                    minute_of_day,
                    season=profile.current_season,
                    month=None,
                ):
                    continue

                score = utility.s(index) / max(cost_minutes, 1.0)
                if best_index is None or score > best_score:
                    best_index = index
                    best_score = score
                    best_cost_minutes = cost_minutes

            if best_index is None:
                break

            attraction = problem.attractions[best_index]
            route_ids.append(attraction.id)
            visited_indices.add(best_index)
            total_time += best_cost_minutes
            total_cost += float(attraction.price_rub)
            current_index = best_index

        route = problem.evaluate_route(route_ids)
        elapsed = time.perf_counter() - started_at
        meta: Dict[str, Any] = {
            "algorithm": self.name,
            "seed": self.seed,
            "n_visited": len(route_ids),
        }
        if not route_ids:
            meta["empty_reason"] = "no_feasible_start"

        return Solution(
            route=route,
            fitness=route.fitness,
            algorithm=self.name,
            seed=self.seed,
            iterations=len(route_ids),
            elapsed_sec=elapsed,
            history=[],
            meta=meta,
        )
