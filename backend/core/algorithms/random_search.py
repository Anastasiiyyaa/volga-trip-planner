"""Random-search baseline for route comparison."""

from __future__ import annotations

import random
import time
from typing import List, Optional

from ..models import Route, Solution
from ..problem import Problem
from .base import BaseOptimizer


class RandomSearch(BaseOptimizer):
    """Evaluates ``k`` random compatible subsets and keeps the best one.

    Accessibility and family-friendliness are filtered before sampling.
    Working hours, time and budget are left to ``ConstraintChecker`` so the
    baseline stays simple and honest. The subset size is capped by
    ``max(1, int(time_limit / 60))`` (in addition to the 10-object limit) so
    short routes do not grab objects from distant regions.
    """

    name = "random_search"

    def __init__(self, seed: int = 42, k: int = 200) -> None:
        super().__init__(seed)
        self.k = max(int(k), 0)

    def solve(self, problem: Problem) -> Solution:
        started_at = time.perf_counter()
        rng = random.Random(self.seed)
        profile = problem.profile
        pool = [
            attraction.id
            for attraction in problem.attractions
            if attraction.accessibility >= profile.accessibility_min
            and (not profile.with_children or attraction.family_friendly)
        ]

        time_limit = max(float(profile.time_limit or 0.0), 0.0)
        heuristic_cap = max(1, int(time_limit / 60.0))

        best_route: Optional[Route] = None
        history: List[float] = []
        for _ in range(self.k):
            if pool:
                shuffled = list(pool)
                rng.shuffle(shuffled)
                upper = min(10, len(shuffled), heuristic_cap)
                lower = min(3, upper)
                length = rng.randint(lower, upper)
                candidate_ids = shuffled[:length]
            else:
                candidate_ids = []
            candidate = problem.evaluate_route(candidate_ids)
            if best_route is None or candidate.fitness > best_route.fitness:
                best_route = candidate
            history.append(best_route.fitness)

        if best_route is None:
            best_route = problem.evaluate_route([])
        elapsed = time.perf_counter() - started_at
        return Solution(
            route=best_route,
            fitness=best_route.fitness,
            algorithm=self.name,
            seed=self.seed,
            iterations=self.k,
            elapsed_sec=elapsed,
            history=history,
            meta={"algorithm": self.name, "seed": self.seed, "k": self.k},
        )
