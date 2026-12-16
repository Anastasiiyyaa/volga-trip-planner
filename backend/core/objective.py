"""Generalised objective function with mode presets (section 1.4.3)."""

from __future__ import annotations

import logging
from typing import Dict, List, Tuple

from .graph import TravelGraph
from .models import Attraction, Route, RouteEval, UserProfile
from .utility import UtilityCalculator

logger = logging.getLogger(__name__)

# (alpha1, alpha2, alpha3) presets for the three route modes.
MODE_ALPHAS: Dict[str, Tuple[float, float, float]] = {
    "balanced": (0.5, 0.25, 0.25),
    "budget": (0.3, 0.20, 0.50),
    "express": (0.7, 0.20, 0.10),
}
DEFAULT_MODE = "balanced"


class ObjectiveFunction:
    """Computes ``F = a1*F1_hat - a2*F2_hat - a3*F3_hat`` for a route."""

    def __init__(
        self,
        profile: UserProfile,
        utility: UtilityCalculator,
        graph: TravelGraph,
        attractions: List[Attraction],
    ) -> None:
        self.profile: UserProfile = profile
        self.utility: UtilityCalculator = utility
        self.graph: TravelGraph = graph
        self.attractions: List[Attraction] = list(attractions)
        self.mode: str = str(profile.mode or DEFAULT_MODE).strip().lower()
        if self.mode not in MODE_ALPHAS:
            logger.warning(
                "ObjectiveFunction: unknown mode %r, using %r", profile.mode, DEFAULT_MODE
            )
            self.mode = DEFAULT_MODE

    def mode_params(self) -> Dict[str, float]:
        alpha1, alpha2, alpha3 = MODE_ALPHAS[self.mode]
        return {"alpha1": alpha1, "alpha2": alpha2, "alpha3": alpha3}

    def alpha(self) -> Tuple[float, float, float]:
        return MODE_ALPHAS[self.mode]

    def s_duration(self, i: int) -> float:
        """Visit duration of attraction ``i`` in minutes for the active mode."""
        attraction = self.attractions[i]
        if self.mode == "express":
            return float(attraction.min_time)
        return (float(attraction.min_time) + float(attraction.max_time)) / 2.0

    def evaluate(self, route: Route) -> RouteEval:
        """Evaluate raw objective components of ``route`` (no penalties)."""
        f1 = 0.0
        f2_travel = 0.0
        f2_visit = 0.0
        f3 = 0.0

        previous_index = self.graph.start_index
        for attraction_id in route.attraction_ids:
            index = self.graph.index_by_id(attraction_id)
            f1 += self.utility.s(index)
            if previous_index is not None:
                f2_travel += self.graph.duration(previous_index, index)
            f2_visit += self.s_duration(index)
            f3 += float(self.attractions[index].price_rub)
            previous_index = index

        f2 = f2_travel + f2_visit

        sum_all_s = self.utility.sum_all_s()
        f1_hat = f1 / sum_all_s if sum_all_s > 0.0 else 0.0

        time_limit = float(self.profile.time_limit or 0.0)
        f2_hat = f2 / time_limit if time_limit > 0.0 else 0.0

        budget = float(self.profile.budget or 0.0)
        f3_hat = f3 / budget if budget > 0.0 else 0.0

        alpha1, alpha2, alpha3 = self.alpha()
        objective = alpha1 * f1_hat - alpha2 * f2_hat - alpha3 * f3_hat

        return RouteEval(
            F1=f1,
            F2=f2,
            F3=f3,
            F1_hat=f1_hat,
            F2_hat=f2_hat,
            F3_hat=f3_hat,
            F=objective,
            feasible=True,
            violations=[],
        )
