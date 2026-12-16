"""Combines objective evaluation and constraint checking into a Route."""

from __future__ import annotations

from typing import List

from .constraints import ConstraintChecker
from .graph import TravelGraph
from .models import Attraction, Route
from .objective import ObjectiveFunction


class RouteEvaluator:
    """Returns a new ``Route`` with fitness and constraint results filled in."""

    def __init__(
        self,
        objective: ObjectiveFunction,
        checker: ConstraintChecker,
        graph: TravelGraph,
        attractions: List[Attraction],
    ) -> None:
        self.objective: ObjectiveFunction = objective
        self.checker: ConstraintChecker = checker
        self.graph: TravelGraph = graph
        self.attractions: List[Attraction] = list(attractions)

    def evaluate(self, route: Route) -> Route:
        """Evaluate a route without mutating the input object."""
        attraction_ids = list(route.attraction_ids)
        evaluation = self.objective.evaluate(Route(attraction_ids=attraction_ids))
        feasible, violations, penalty = self.checker.check(
            Route(attraction_ids=attraction_ids)
        )

        total_distance = 0.0
        previous_index = self.graph.start_index
        for attraction_id in attraction_ids:
            index = self.graph.index_by_id(attraction_id)
            if previous_index is not None:
                total_distance += self.graph.distance(previous_index, index)
            previous_index = index

        return Route(
            attraction_ids=attraction_ids,
            total_utility=evaluation.F1,
            total_time=evaluation.F2,
            total_cost=evaluation.F3,
            total_distance_km=total_distance,
            fitness=evaluation.F - penalty,
            feasible=feasible,
            violations=list(violations),
        )
