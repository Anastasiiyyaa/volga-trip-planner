"""Problem container and factory uniting all core components."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Union

from .constraints import ConstraintChecker
from .data import load_attractions
from .graph import TravelGraph
from .models import Attraction, Route, UserProfile
from .objective import ObjectiveFunction
from .route_evaluator import RouteEvaluator
from .utility import UtilityCalculator


@dataclass
class Problem:
    """Everything an optimisation algorithm needs to evaluate routes."""

    graph: TravelGraph
    profile: UserProfile
    attractions: List[Attraction]
    utility: UtilityCalculator
    objective: ObjectiveFunction
    checker: ConstraintChecker
    evaluator: RouteEvaluator

    def evaluate_route(self, attraction_ids: List[int]) -> Route:
        return self.evaluator.evaluate(Route(attraction_ids=list(attraction_ids)))

    def n(self) -> int:
        """Number of real attraction vertices (excluding the start point)."""
        return len(self.attractions)

    def ids(self) -> List[int]:
        return [attraction.id for attraction in self.attractions]

    def index(self, attraction_id: int) -> int:
        return self.graph.index_by_id(attraction_id)

    def start_index(self) -> Optional[int]:
        return self.graph.start_index


def build_problem_from_csv(
    csv_path: Union[str, Path],
    profile: UserProfile,
    matrices_dir: Optional[Union[str, Path]] = None,
    strict_hours: bool = False,
) -> Problem:
    """Load attractions and wire graph, utility, objective and constraints."""
    attractions = load_attractions(csv_path)
    graph = TravelGraph(
        attractions,
        matrices_dir=matrices_dir,
        transport=profile.transport,
        start_point=profile.start_point,
    )
    utility = UtilityCalculator(attractions, profile)
    objective = ObjectiveFunction(profile, utility, graph, attractions)
    checker = ConstraintChecker(
        profile,
        graph,
        attractions,
        utility,
        objective,
        strict_hours=strict_hours,
    )
    evaluator = RouteEvaluator(objective, checker, graph, attractions)
    return Problem(
        graph=graph,
        profile=profile,
        attractions=attractions,
        utility=utility,
        objective=objective,
        checker=checker,
        evaluator=evaluator,
    )
