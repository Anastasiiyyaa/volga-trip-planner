"""Route optimisation application service.

Wires the isolated algorithmic core (``core/``) with weather lookup, traffic
overrides, the active route plan and HTTP-facing response schemas. This module
contains no Flask imports; HTTP blueprints translate requests/responses only.
"""

from __future__ import annotations

import copy
import dataclasses
import logging
import statistics
import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import config
from api.schemas import (
    AlgorithmInfo,
    AlgorithmsResponse,
    ExperimentRequest,
    ExperimentResponse,
    MarkVisitedRequest,
    MarkVisitedResponse,
    OverridesResponse,
    ReplanRequest,
    RoutePoint,
    RouteRequest,
    RouteResponse,
    SchemaError,
    TriggerRequest,
    TriggerResponse,
)
from core.algorithms import ALGORITHMS
from core.constraints import ConstraintChecker
from core.data import load_attractions
from core.models import Attraction, UserProfile
from core.objective import ObjectiveFunction
from core.problem import Problem, build_problem_from_csv
from core.route_evaluator import RouteEvaluator
from core.traffic import TrafficModel, TrafficOverrides, apply_traffic
from core.utility import UtilityCalculator
from services.weather_service import WeatherService

logger = logging.getLogger(__name__)

ALLOWED_WEATHER_STATUSES = {"clear", "rain", "unknown"}

ALGORITHM_DESCRIPTIONS: Dict[str, str] = {
    "greedy": (
        "Жадный алгоритм: на каждом шаге добавляет объект с максимальной "
        "полезностью на минуту пути и осмотра среди допустимых по времени, "
        "бюджету, доступности, семейным ограничениям и часам работы."
    ),
    "random_search": (
        "Случайный перебор (baseline): генерирует k случайных совместимых "
        "наборов объектов и оставляет лучший по fitness; ограничения "
        "времени, бюджета и часов работы проверяются оценщиком маршрута."
    ),
}

ALGORITHM_PARAMS: Dict[str, Dict[str, str]] = {
    "greedy": {
        "seed": "seed для совместимости интерфейса (алгоритм детерминирован)",
    },
    "random_search": {
        "seed": "начальное зерно генератора случайных чисел",
        "k": "число случайных попыток (по умолчанию 200)",
    },
}


def _format_clock(minutes: float) -> str:
    total = int(round(float(minutes))) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def _visit_duration(mode: str, attraction: Attraction) -> float:
    if str(mode).strip().lower() == "express":
        return float(attraction.min_time)
    return (float(attraction.min_time) + float(attraction.max_time)) / 2.0


def _scale_graph_durations(graph: Any, factor: float) -> Any:
    """Return a copy of ``graph`` with every off-diagonal duration scaled."""
    scaled = copy.copy(graph)
    scaled.distance_matrix = [list(row) for row in graph.distance_matrix]
    duration: List[List[float]] = []
    for i, row in enumerate(graph.duration_matrix):
        duration.append(
            [0.0 if i == j else float(value) * factor for j, value in enumerate(row)]
        )
    scaled.duration_matrix = duration
    return scaled


def _subset_graph(graph: Any, keep_indices: List[int]) -> Any:
    """Extract a subgraph over ``keep_indices`` plus the start vertex (if any)."""
    subset_attractions = [graph.attractions[index] for index in keep_indices]
    order = list(keep_indices)
    has_start = graph.start_index is not None
    if has_start:
        order.append(graph.start_index)

    distance = [
        [float(graph.distance_matrix[src][dst]) for dst in order] for src in order
    ]
    duration = [
        [float(graph.duration_matrix[src][dst]) for dst in order] for src in order
    ]

    subset = copy.copy(graph)
    subset.attractions = subset_attractions
    subset._id_to_index = {
        attraction.id: index for index, attraction in enumerate(subset_attractions)
    }
    subset.start_index = len(keep_indices) if has_start else None
    subset.distance_matrix = distance
    subset.duration_matrix = duration
    return subset


def _build_problem(
    graph: Any,
    attractions: List[Attraction],
    profile: UserProfile,
    strict_hours: bool = False,
) -> Problem:
    utility = UtilityCalculator(attractions, profile)
    objective = ObjectiveFunction(profile, utility, graph, attractions)
    checker = ConstraintChecker(
        profile, graph, attractions, utility, objective, strict_hours=strict_hours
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


class RouteOptimizationService:
    """Optimise, replan and track route sessions with weather and traffic."""

    def __init__(
        self,
        overrides: TrafficOverrides,
        weather: WeatherService,
        traffic_model: Optional[TrafficModel] = None,
        csv_path: Optional[Any] = None,
        matrices_dir: Optional[Any] = None,
    ) -> None:
        self.overrides: TrafficOverrides = overrides
        self.weather: WeatherService = weather
        self.traffic_model: TrafficModel = traffic_model or TrafficModel(
            weekend_factor=float(getattr(config, "TRAFFIC_WEEKEND_FACTOR", 0.9))
        )
        self.csv_path: Path = Path(
            csv_path
            if csv_path is not None
            else getattr(config, "ATTRACTIONS_CSV", "data/attractions.csv")
        )
        self.matrices_dir: Optional[Path] = (
            Path(
                matrices_dir
                if matrices_dir is not None
                else getattr(config, "OSRM_MATRICES_DIR", "data/matrices")
            )
            if (matrices_dir is not None or getattr(config, "OSRM_MATRICES_DIR", None) is not None)
            else None
        )
        self._known_ids: Optional[Set[int]] = None
        self._last_plan: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------------
    # Public operations
    # ------------------------------------------------------------------

    def optimize(self, request: RouteRequest) -> RouteResponse:
        """Run one optimisation for ``request`` and remember the plan."""
        return self._run_solve(
            request,
            start_point=request.start_point,
            excluded_ids=None,
            replan_triggered=False,
            replan_reason=None,
            meta_extra=None,
            record_plan=True,
        )

    def algorithms_info(self) -> AlgorithmsResponse:
        """Describe every registered algorithm and its parameters."""
        algorithms = [
            AlgorithmInfo(
                name=name,
                description=ALGORITHM_DESCRIPTIONS.get(
                    name, "Зарегистрированный алгоритм оптимизации маршрута."
                ),
                params=dict(ALGORITHM_PARAMS.get(name, {})),
            )
            for name in sorted(ALGORITHMS)
        ]
        return AlgorithmsResponse(algorithms=algorithms, available_seeds=[])

    def run_experiment(self, request: ExperimentRequest) -> ExperimentResponse:
        """Run every requested algorithm across seeds (researcher role only)."""
        role = str(getattr(config, "APP_ROLE", "researcher")).strip().lower()
        if role != "researcher":
            raise SchemaError(
                "Experiment endpoint is available only for APP_ROLE=researcher",
                status_code=403,
            )
        if request.base is None:
            raise SchemaError("Field 'base' is required")
        if not request.algorithms:
            raise SchemaError("Field 'algorithms' must be a non-empty list")
        for name in request.algorithms:
            self._ensure_algorithm(name)
        if request.seeds:
            seeds = [int(seed) for seed in request.seeds]
        else:
            seeds = [int(request.base.seed) + offset for offset in range(int(request.runs))]
        if len(seeds) > 50:
            raise SchemaError("At most 50 runs are allowed")

        results: List[Dict[str, Any]] = []
        for algorithm_name in request.algorithms:
            for seed in seeds:
                run_request = replace(
                    request.base, algorithm=algorithm_name, seed=seed
                )
                response = self._run_solve(
                    run_request,
                    start_point=run_request.start_point,
                    excluded_ids=None,
                    replan_triggered=False,
                    replan_reason=None,
                    meta_extra=None,
                    record_plan=False,
                )
                results.append(
                    {
                        "algorithm": algorithm_name,
                        "seed": seed,
                        "fitness": float(response.fitness),
                        "feasible": bool(response.feasible),
                        "n_visited": int(response.n_visited),
                        "elapsed_sec": float(response.elapsed_sec),
                        "iterations": int(response.iterations),
                    }
                )

        summary: List[Dict[str, Any]] = []
        for algorithm_name in request.algorithms:
            items = [
                item
                for item in results
                if item["algorithm"] == algorithm_name
            ]
            count = len(items)
            fitnesses = [item["fitness"] for item in items]
            visited_counts = [item["n_visited"] for item in items]
            elapsed_values = [item["elapsed_sec"] for item in items]
            feasible_count = sum(1 for item in items if item["feasible"])
            summary.append(
                {
                    "algorithm": algorithm_name,
                    "mean_fitness": (
                        statistics.fmean(fitnesses) if fitnesses else 0.0
                    ),
                    "std_fitness": (
                        statistics.pstdev(fitnesses) if fitnesses else 0.0
                    ),
                    "best_fitness": max(fitnesses) if fitnesses else 0.0,
                    "mean_n_visited": (
                        statistics.fmean(visited_counts) if visited_counts else 0.0
                    ),
                    "mean_elapsed_sec": (
                        statistics.fmean(elapsed_values) if elapsed_values else 0.0
                    ),
                    "feasibility_rate": (
                        feasible_count / count if count else 0.0
                    ),
                }
            )
        return ExperimentResponse(results=results, summary=summary)

    def mark_visited(self, request: MarkVisitedRequest) -> MarkVisitedResponse:
        """Compare actual arrival with the active plan and replan if late.

        ``deviation = actual_arrival_min - planned_arrival_min``. A replan is
        triggered only when ``deviation > LATE_ARRIVAL_THRESHOLD_MIN``, the
        client allows it (``replan_if_late``), ``AUTO_REPLAN_ENABLED`` is true
        and ``base_request`` was supplied. Early arrival gives a negative
        deviation and never triggers a replan.

        TODO (future): "slow movement" detection. If the user has not marked
        any new point for a while and the estimated travel time to the next
        point has already elapsed by a factor of 1.5, that should also be a
        trigger. Not implemented in this MVP.
        """
        self._ensure_known_attraction(request.attraction_id)
        plan = self._last_plan

        visited_ids: List[int] = []
        if plan is not None:
            for value in plan.get("visited_ids", []) or []:
                item = int(value)
                if item not in visited_ids:
                    visited_ids.append(item)
        for value in request.visited_ids or []:
            item = int(value)
            if item not in visited_ids:
                visited_ids.append(item)
        if request.attraction_id not in visited_ids:
            visited_ids.append(request.attraction_id)

        deviation_min = 0
        replan_reason: Optional[str] = None
        if plan is None:
            replan_reason = "no_plan"
        else:
            arrivals = plan.get("arrivals_by_id", {}) or {}
            planned = arrivals.get(request.attraction_id)
            if planned is not None:
                deviation_min = int(request.actual_arrival_time_min) - int(planned)

        threshold = int(getattr(config, "LATE_ARRIVAL_THRESHOLD_MIN", 20))
        auto_replan_enabled = bool(getattr(config, "AUTO_REPLAN_ENABLED", True))
        should_replan = (
            plan is not None
            and replan_reason is None
            and request.base_request is not None
            and bool(request.replan_if_late)
            and auto_replan_enabled
            and deviation_min > threshold
        )

        if should_replan:
            if request.current_position is None:
                raise SchemaError(
                    "Field 'current_position' is required for replan"
                )
            assert request.base_request is not None
            base_values = {
                item.name: getattr(request.base_request, item.name)
                for item in dataclasses.fields(RouteRequest)
            }
            replan_request = ReplanRequest(
                **base_values,
                current_position=request.current_position,
                visited_ids=visited_ids,
                replan_reason="time_deviation",
            )
            new_route = self.replan(
                replan_request, replan_reason="time_deviation"
            )
            return MarkVisitedResponse(
                visited_ids=visited_ids,
                deviation_min=deviation_min,
                replan_triggered=True,
                replan_reason="time_deviation",
                route=new_route,
            )

        if plan is not None:
            plan["visited_ids"] = visited_ids
        return MarkVisitedResponse(
            visited_ids=visited_ids,
            deviation_min=deviation_min,
            replan_triggered=False,
            replan_reason=replan_reason,
            route=None,
        )

    def trigger(self, request: TriggerRequest) -> TriggerResponse:
        """Apply a manual rain/traffic trigger (or log a late report).

        This endpoint never replans automatically: the client calls
        ``POST /api/route/replan`` separately if a new route is needed.
        Repeated triggers at the same rounded point overwrite TTL/factor.
        """
        lat, lon = float(request.position[0]), float(request.position[1])
        ttl_min = max(int(request.ttl_min), 0)
        if request.kind == "rain":
            self.overrides.set_rain(lat, lon, ttl_min)
            logger.info(
                "Manual rain trigger at (%.4f, %.4f), ttl=%d min",
                lat,
                lon,
                ttl_min,
            )
        elif request.kind == "traffic":
            factor = float(request.factor)
            self.overrides.set_traffic(lat, lon, factor, ttl_min)
            logger.info(
                "Manual traffic trigger at (%.4f, %.4f), factor=%.2f, ttl=%d min",
                lat,
                lon,
                factor,
                ttl_min,
            )
        elif request.kind == "late":
            logger.info(
                "Manual late report at (%.4f, %.4f), session=%s",
                lat,
                lon,
                request.session_id,
            )
        else:
            raise SchemaError("Field 'kind' must be one of: rain, traffic, late")

        overrides_active = {
            "rain": bool(self.overrides.get_rain(lat, lon)),
            "traffic_factor": self.overrides.get_traffic(lat, lon),
        }
        expires_at = time.time() + ttl_min * 60.0
        return TriggerResponse(
            kind=request.kind,
            expires_at=float(expires_at),
            overrides_active=overrides_active,
        )

    def overrides_snapshot(self) -> OverridesResponse:
        """Sweep expired overrides and return active rain/traffic points."""
        self.overrides.sweep()
        snapshot = self.overrides.snapshot()
        return OverridesResponse(
            rain_points=list(snapshot.get("rain_points", [])),
            traffic_points=list(snapshot.get("traffic_points", [])),
        )

    def replan(
        self, request: ReplanRequest, replan_reason: Optional[str] = None
    ) -> RouteResponse:
        """Rebuild the route from ``current_position`` without ``visited_ids``."""
        current_position = request.current_position
        if current_position is None:
            raise SchemaError("Field 'current_position' is required")
        start = (float(current_position[0]), float(current_position[1]))
        visited_ids = [int(value) for value in (request.visited_ids or [])]
        reason = replan_reason or request.replan_reason or "manual"
        return self._run_solve(
            request,
            start_point=start,
            excluded_ids=set(visited_ids),
            replan_triggered=True,
            replan_reason=reason,
            meta_extra={
                "replan": True,
                "visited_ids": visited_ids,
                "current_position": [start[0], start[1]],
                "replan_reason": reason,
            },
            record_plan=True,
        )

    # ------------------------------------------------------------------
    # Internal pipeline
    # ------------------------------------------------------------------

    def _ensure_known_attraction(self, attraction_id: int) -> None:
        if self._known_ids is None:
            attractions = load_attractions(self.csv_path)
            self._known_ids = {int(attraction.id) for attraction in attractions}
        if int(attraction_id) not in self._known_ids:
            raise SchemaError(f"Unknown attraction_id: {attraction_id}")

    def _ensure_algorithm(self, name: str) -> None:
        if name not in ALGORITHMS:
            available = sorted(ALGORITHMS)
            raise SchemaError(
                f"Unknown algorithm: {name}. Available: {', '.join(available)}",
                status_code=422,
                extra={
                    "available": available,
                    "available_algorithms": available,
                },
            )

    def _resolve_weather(
        self,
        request: RouteRequest,
        start_point: Optional[Tuple[float, float]],
    ) -> str:
        if request.force_rain:
            if start_point is None:
                raise SchemaError("force_rain=true requires start_point")
            ttl = (
                int(request.rain_ttl_min)
                if request.rain_ttl_min is not None
                else int(getattr(config, "RAIN_OVERRIDE_TTL_MIN", 60))
            )
            self.overrides.set_rain(start_point[0], start_point[1], ttl)
            return "rain"
        if request.weather_override:
            status = str(request.weather_override).strip().lower()
            return status if status in ALLOWED_WEATHER_STATUSES else "unknown"
        if start_point is not None:
            status = str(
                self.weather.get_weather(start_point[0], start_point[1]) or "unknown"
            ).strip().lower()
            return status if status in ALLOWED_WEATHER_STATUSES else "unknown"
        return "clear"

    def _run_solve(
        self,
        request: RouteRequest,
        *,
        start_point: Optional[Tuple[float, float]],
        excluded_ids: Optional[Set[int]],
        replan_triggered: bool,
        replan_reason: Optional[str],
        meta_extra: Optional[Dict[str, Any]],
        record_plan: bool,
    ) -> RouteResponse:
        self._ensure_algorithm(request.algorithm)
        algorithm_name = request.algorithm

        weather = self._resolve_weather(request, start_point)

        profile = UserProfile(
            budget=float(request.budget),
            time_limit=float(request.time_limit),
            transport=request.transport,
            mode=request.mode,
            start_point=start_point,
            interests=dict(request.preferences or {}),
            with_children=bool(request.with_children),
            accessibility_min=int(request.accessibility_min),
            current_season=request.current_season,
            weather=weather,
            start_time=int(request.start_time),
            start_weekday=int(request.start_weekday),
        )

        base_problem = build_problem_from_csv(
            self.csv_path, profile, matrices_dir=self.matrices_dir
        )
        base_graph = base_problem.graph

        # Manual traffic trigger ("traffic jam here").
        if request.force_traffic:
            if start_point is None:
                raise SchemaError("force_traffic=true requires start_point")
            factor = float(
                request.traffic_factor
                if request.traffic_factor is not None
                else getattr(config, "TRAFFIC_DEFAULT_FACTOR", 2.0)
            )
            ttl = (
                int(request.traffic_ttl_min)
                if request.traffic_ttl_min is not None
                else int(getattr(config, "TRAFFIC_OVERRIDE_TTL_MIN", 60))
            )
            self.overrides.set_traffic(start_point[0], start_point[1], factor, ttl)

        if start_point is not None:
            rain_override_active = bool(
                self.overrides.get_rain(start_point[0], start_point[1])
            )
            traffic_override_factor = self.overrides.get_traffic(
                start_point[0], start_point[1]
            )
        else:
            rain_override_active = False
            traffic_override_factor = None

        traffic_enabled = bool(request.traffic_enabled)
        traffic_applied = False
        effective_graph = base_graph
        if traffic_enabled:
            effective_graph = apply_traffic(
                base_graph,
                self.traffic_model,
                self.overrides,
                profile.start_time,
                profile.start_weekday,
            )
            if request.traffic_override is not None:
                effective_graph = _scale_graph_durations(
                    effective_graph, float(request.traffic_override)
                )
            traffic_applied = True

        traffic_override_disabled = False
        if not traffic_enabled:
            has_any_traffic_override = bool(
                self.overrides.snapshot().get("traffic_points")
            )
            if (
                traffic_override_factor is not None
                or has_any_traffic_override
                or request.traffic_override is not None
            ):
                traffic_override_disabled = True

        full_problem = (
            _build_problem(
                effective_graph,
                base_problem.attractions,
                profile,
                strict_hours=base_problem.checker.strict_hours,
            )
            if traffic_applied
            else base_problem
        )

        # Replan: exclude visited attractions from the solver graph/problem.
        if excluded_ids:
            keep_indices = [
                index
                for index, attraction in enumerate(base_problem.attractions)
                if attraction.id not in excluded_ids
            ]
            solver_graph = _subset_graph(effective_graph, keep_indices)
            solver_attractions = [
                base_problem.attractions[index] for index in keep_indices
            ]
            solver_problem = _build_problem(
                solver_graph,
                solver_attractions,
                profile,
                strict_hours=base_problem.checker.strict_hours,
            )
        else:
            solver_problem = full_problem

        optimizer_cls = ALGORITHMS[algorithm_name]
        optimizer = optimizer_cls(seed=int(request.seed))
        solution = optimizer.solve(solver_problem)

        route_ids = list(solution.route.attraction_ids)
        route_points: List[RoutePoint] = []
        arrivals_by_id: Dict[int, int] = {}
        attractions_by_id = {
            attraction.id: attraction for attraction in base_problem.attractions
        }
        utility_full = base_problem.utility
        base_index = {
            attraction.id: index
            for index, attraction in enumerate(base_problem.attractions)
        }

        previous_index = base_graph.start_index
        cumulative = 0.0
        multiplier_ratios: List[float] = []
        for attraction_id in route_ids:
            index = base_index[attraction_id]
            attraction = attractions_by_id[attraction_id]
            if previous_index is not None:
                leg_distance = base_graph.distance(previous_index, index)
                leg_duration = base_graph.duration(previous_index, index)
                leg_duration_effective = effective_graph.duration(
                    previous_index, index
                )
            else:
                leg_distance = 0.0
                leg_duration = 0.0
                leg_duration_effective = 0.0
            if leg_duration > 1e-9:
                multiplier_ratios.append(leg_duration_effective / leg_duration)
            visit_duration = _visit_duration(profile.mode, attraction)

            cumulative += leg_duration_effective
            arrival_time = int(round(cumulative))
            arrivals_by_id[attraction_id] = arrival_time
            route_points.append(
                RoutePoint(
                    attraction_id=attraction_id,
                    name=attraction.name,
                    arrival_time=arrival_time,
                    arrival_clock=_format_clock(profile.start_time + arrival_time),
                    visit_duration_min=visit_duration,
                    cost_rub=float(attraction.price_rub),
                    leg_distance_km=float(leg_distance),
                    leg_duration_min=float(leg_duration),
                    leg_duration_effective_min=float(leg_duration_effective),
                    S_effective=float(utility_full.s(index)),
                    category=attraction.category,
                    region=attraction.region,
                )
            )
            cumulative += visit_duration
            previous_index = index

        avg_multiplier = (
            sum(multiplier_ratios) / len(multiplier_ratios)
            if multiplier_ratios
            else 1.0
        )

        meta: Dict[str, Any] = dict(solution.meta or {})
        meta.update(
            {
                "algorithm": algorithm_name,
                "elapsed_sec": float(solution.elapsed_sec),
                "iterations": int(solution.iterations),
                "seed": int(request.seed),
                "traffic_enabled": traffic_enabled,
                "traffic_multiplier": float(avg_multiplier),
                "weather": weather,
            }
        )
        if meta_extra:
            meta.update(meta_extra)
        if traffic_override_disabled:
            meta["traffic_override_disabled"] = True

        response_algorithm = str(solution.algorithm or algorithm_name)
        response = RouteResponse(
            route=route_points,
            n_visited=len(route_ids),
            total_utility=float(solution.route.total_utility),
            total_time_min=float(solution.route.total_time),
            total_time_limit_min=int(profile.time_limit),
            total_cost_rub=float(solution.route.total_cost),
            total_budget_rub=float(profile.budget),
            total_distance_km=float(solution.route.total_distance_km),
            feasible=bool(solution.route.feasible),
            violations=list(solution.route.violations),
            fitness=float(solution.fitness),
            algorithm=response_algorithm,
            elapsed_sec=float(solution.elapsed_sec),
            iterations=int(solution.iterations),
            history=[float(value) for value in solution.history],
            weather=weather,
            traffic_applied=traffic_applied,
            replan_triggered=replan_triggered,
            replan_reason=replan_reason,
            overrides_active={
                "rain": rain_override_active,
                "traffic_factor": traffic_override_factor,
            },
            meta=meta,
        )

        if record_plan:
            plan_visited = (
                list(meta_extra.get("visited_ids", []))
                if meta_extra and "visited_ids" in meta_extra
                else []
            )
            self._last_plan = {
                "arrivals_by_id": arrivals_by_id,
                "route_ids": route_ids,
                "request": request,
                "visited_ids": plan_visited,
                "weather": weather,
            }
        return response


__all__ = ["RouteOptimizationService"]
