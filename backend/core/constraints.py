"""Route constraint checking: time, budget, accessibility, hours, duplicates."""

from __future__ import annotations

from typing import List, Optional, Tuple

from .graph import TravelGraph
from .models import Attraction, Route, UserProfile
from .objective import ObjectiveFunction
from .utility import UtilityCalculator

EPSILON = 1e-9


class ConstraintChecker:
    """Checks a route against the user profile and computes a penalty."""

    def __init__(
        self,
        profile: UserProfile,
        graph: TravelGraph,
        attractions: List[Attraction],
        utility: UtilityCalculator,
        objective: ObjectiveFunction,
        strict_hours: bool = False,
    ) -> None:
        self.profile: UserProfile = profile
        self.graph: TravelGraph = graph
        self.attractions: List[Attraction] = list(attractions)
        self.utility: UtilityCalculator = utility
        self.objective: ObjectiveFunction = objective
        self.strict_hours: bool = bool(strict_hours)

    def check(self, route: Route) -> Tuple[bool, List[str], float]:
        """Return ``(feasible, violations, penalty)`` for the route."""
        violations: List[str] = []
        penalty = 0.0

        evaluation = self.objective.evaluate(route)
        f2 = evaluation.F2
        f3 = evaluation.F3

        # 1. Time limit.
        time_limit = max(float(self.profile.time_limit or 0.0), 0.0)
        if f2 > time_limit + EPSILON:
            violations.append("time")
            penalty += 1000.0 * (f2 - time_limit) / max(time_limit, 1.0)

        # 2. Budget.
        budget = max(float(self.profile.budget or 0.0), 0.0)
        if f3 > budget + EPSILON:
            violations.append("budget")
            penalty += 1000.0 * (f3 - budget) / max(budget, 1.0)

        route_indices: List[int] = []
        for attraction_id in route.attraction_ids:
            index = self.graph.index_by_id(attraction_id)
            route_indices.append(index)
            attraction = self.attractions[index]

            # 3. Accessibility.
            if attraction.accessibility < self.profile.accessibility_min:
                violations.append(f"accessibility:{attraction.id}")

            # 4. Family friendliness.
            if self.profile.with_children and not attraction.family_friendly:
                violations.append(f"family:{attraction.id}")

        # 5. Working hours simulation.
        self._check_working_hours(route_indices, violations)

        # 6. Duplicates sanity check.
        if len(set(route.attraction_ids)) < len(route.attraction_ids):
            violations.append("duplicates")

        return len(violations) == 0, violations, penalty

    def _check_working_hours(
        self, route_indices: List[int], violations: List[str]
    ) -> None:
        start_time = float(
            540 if self.profile.start_time is None else self.profile.start_time
        )
        start_weekday = int(self.profile.start_weekday or 0) % 7
        season = self.profile.current_season

        time = start_time
        previous_index: Optional[int] = self.graph.start_index

        for index in route_indices:
            if previous_index is not None:
                time += self.graph.duration(previous_index, index)
            weekday = (start_weekday + int(time // 1440)) % 7
            minute_of_day = int(time % 1440)
            attraction = self.attractions[index]
            working_hours = attraction.working_hours
            is_open = working_hours.is_open(
                weekday,
                minute_of_day,
                season=season,
                month=None,
            )
            if not is_open:
                violations.append(f"hours:{attraction.id}")
            if working_hours.unknown and self.strict_hours:
                violations.append(f"hours_unknown:{attraction.id}")
            time += self.objective.s_duration(index)
            previous_index = index
