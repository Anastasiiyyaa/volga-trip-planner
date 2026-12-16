"""Request/response schemas and validation helpers for the route HTTP API.

All request parsing raises ``SchemaError`` (a ``DomainError`` with HTTP status
400 unless stated otherwise), so endpoints stay free of ad-hoc try/except
blocks and the shared domain error handler produces a consistent JSON
``{"error": ...}`` payload. Unknown algorithms raise a 422 error carrying the
list of available algorithm names.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import config
from domain.interfaces import DomainError

ALLOWED_TRANSPORTS = {"car", "foot"}
ALLOWED_MODES = {"balanced", "budget", "express"}
ALLOWED_SEASONS = {"s", "sp", "au", "w"}
ALLOWED_WEATHERS = {"clear", "rain", "unknown"}
ALLOWED_TRIGGER_KINDS = {"rain", "traffic", "late"}

_MISSING = object()


class SchemaError(DomainError):
    """Validation error with an optional payload merged into the JSON body."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, status_code)
        self.extra: Dict[str, Any] = dict(extra or {})


# ---------------------------------------------------------------------------
# Primitive validators
# ---------------------------------------------------------------------------


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _to_float(value: Any, name: str) -> float:
    if not _is_number(value):
        raise SchemaError(f"Field '{name}' must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise SchemaError(f"Field '{name}' must be a finite number")
    return number


def _to_int(value: Any, name: str) -> int:
    if isinstance(value, bool):
        raise SchemaError(f"Field '{name}' must be an integer")
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            try:
                number = float(text)
            except ValueError as exc:
                raise SchemaError(f"Field '{name}' must be an integer") from exc
            if math.isfinite(number) and number.is_integer():
                return int(number)
    raise SchemaError(f"Field '{name}' must be an integer")


def _to_bool(value: Any, name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
    raise SchemaError(f"Field '{name}' must be a boolean")


def _to_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise SchemaError(f"Field '{name}' must be a string")
    return value.strip()


def _to_optional_str(value: Any, name: str) -> Optional[str]:
    if value is None:
        return None
    text = _to_str(value, name)
    return text or None


def _parse_point(value: Any, name: str) -> Tuple[float, float]:
    if isinstance(value, str):
        parts = [part.strip() for part in value.split(",")]
        if len(parts) != 2:
            raise SchemaError(
                f"Field '{name}' must be [latitude, longitude]"
            )
        try:
            lat, lon = float(parts[0]), float(parts[1])
        except ValueError as exc:
            raise SchemaError(
                f"Field '{name}' must be [latitude, longitude]"
            ) from exc
    elif isinstance(value, (list, tuple)) and len(value) == 2:
        lat = _to_float(value[0], f"{name}[0]")
        lon = _to_float(value[1], f"{name}[1]")
    else:
        raise SchemaError(f"Field '{name}' must be [latitude, longitude]")
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise SchemaError(f"Field '{name}' must contain finite coordinates")
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise SchemaError(f"Field '{name}' coordinates are out of range")
    return float(lat), float(lon)


def _to_int_list(value: Any, name: str) -> List[int]:
    if value is None:
        return []
    if not isinstance(value, (list, tuple)):
        raise SchemaError(f"Field '{name}' must be a list of integers")
    return [_to_int(item, f"{name}[{index}]") for index, item in enumerate(value)]


def _to_preferences(value: Any) -> Dict[str, float]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise SchemaError("Field 'preferences' must be an object")
    result: Dict[str, float] = {}
    for key, weight in value.items():
        if not isinstance(key, str) or not key.strip():
            raise SchemaError("Preference keys must be non-empty strings")
        result[key.strip()] = _to_float(weight, f"preferences.{key}")
    return result


def _default_ttl(kind: str) -> int:
    if kind == "rain":
        return int(getattr(config, "RAIN_OVERRIDE_TTL_MIN", 60))
    return int(getattr(config, "TRAFFIC_OVERRIDE_TTL_MIN", 60))


def _default_traffic_factor() -> float:
    return float(getattr(config, "TRAFFIC_DEFAULT_FACTOR", 2.0))


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


@dataclass
class RouteRequest:
    region: Optional[str] = None
    budget: float = 0.0
    time_limit: int = 480
    transport: str = "car"
    preferences: Dict[str, float] = field(default_factory=dict)
    mode: str = "balanced"
    algorithm: str = "greedy"
    start_point: Optional[Tuple[float, float]] = None
    start_time: int = 540  # 09:00 in minutes from midnight
    start_weekday: int = 0  # 0=Mon .. 6=Sun
    with_children: bool = False
    accessibility_min: int = 0
    current_season: Optional[str] = None
    weather_override: Optional[str] = None
    force_rain: bool = False
    rain_ttl_min: int = 60
    force_traffic: bool = False
    traffic_factor: float = 2.0
    traffic_ttl_min: int = 60
    traffic_enabled: bool = True
    traffic_override: Optional[float] = None
    seed: int = 42


@dataclass
class ReplanRequest(RouteRequest):
    current_position: Optional[Tuple[float, float]] = None
    visited_ids: List[int] = field(default_factory=list)
    replan_reason: Optional[str] = None


@dataclass
class MarkVisitedRequest:
    attraction_id: int = 0
    actual_arrival_time_min: int = 0
    current_position: Optional[Tuple[float, float]] = None
    session_id: Optional[str] = None
    replan_if_late: bool = True
    base_request: Optional[RouteRequest] = None
    visited_ids: List[int] = field(default_factory=list)


@dataclass
class TriggerRequest:
    kind: str = "rain"
    position: Tuple[float, float] = (0.0, 0.0)
    factor: float = 2.0
    ttl_min: int = 60
    session_id: Optional[str] = None


@dataclass
class ExperimentRequest:
    base: Optional[RouteRequest] = None
    algorithms: List[str] = field(default_factory=list)
    runs: int = 10
    seeds: Optional[List[int]] = None


def parse_route_request(data: Any) -> RouteRequest:
    """Validate and convert a JSON object into ``RouteRequest``."""
    if not isinstance(data, dict):
        raise SchemaError("Request body must be a JSON object")

    if data.get("budget") is None:
        raise SchemaError("Field 'budget' is required")
    budget = _to_float(data.get("budget"), "budget")
    if budget < 0.0:
        raise SchemaError("Field 'budget' must be >= 0")

    if data.get("time_limit") is None:
        raise SchemaError("Field 'time_limit' is required")
    time_limit = _to_int(data.get("time_limit"), "time_limit")
    if time_limit <= 0:
        raise SchemaError("Field 'time_limit' must be > 0")

    transport_raw = data.get("transport", "car")
    if transport_raw is None:
        transport_raw = "car"
    transport = _to_str(transport_raw, "transport").lower()
    if transport not in ALLOWED_TRANSPORTS:
        raise SchemaError(
            "Field 'transport' must be one of: car, foot"
        )

    mode_raw = data.get("mode", "balanced")
    if mode_raw is None:
        mode_raw = "balanced"
    mode = _to_str(mode_raw, "mode").lower()
    if mode not in ALLOWED_MODES:
        raise SchemaError(
            "Field 'mode' must be one of: balanced, budget, express"
        )

    algorithm_raw = data.get("algorithm", "greedy")
    if algorithm_raw is None:
        algorithm_raw = "greedy"
    algorithm = _to_str(algorithm_raw, "algorithm")
    if not algorithm:
        raise SchemaError("Field 'algorithm' must not be empty")

    start_point: Optional[Tuple[float, float]] = None
    if data.get("start_point") is not None:
        start_point = _parse_point(data.get("start_point"), "start_point")

    start_time = (
        _to_int(data.get("start_time"), "start_time")
        if data.get("start_time") is not None
        else 540
    )
    if start_time < 0:
        raise SchemaError("Field 'start_time' must be >= 0")

    start_weekday = (
        _to_int(data.get("start_weekday"), "start_weekday")
        if data.get("start_weekday") is not None
        else 0
    )
    if not 0 <= start_weekday <= 6:
        raise SchemaError("Field 'start_weekday' must be in 0..6")

    with_children = (
        _to_bool(data.get("with_children"), "with_children")
        if data.get("with_children") is not None
        else False
    )
    accessibility_min = (
        _to_int(data.get("accessibility_min"), "accessibility_min")
        if data.get("accessibility_min") is not None
        else 0
    )
    if accessibility_min < 0:
        raise SchemaError("Field 'accessibility_min' must be >= 0")

    current_season_raw = data.get("current_season")
    current_season: Optional[str] = None
    if current_season_raw is not None and str(current_season_raw).strip():
        current_season = _to_str(current_season_raw, "current_season").lower()
        if current_season not in ALLOWED_SEASONS:
            raise SchemaError(
                "Field 'current_season' must be one of: s, sp, au, w"
            )

    weather_override_raw = data.get("weather_override")
    weather_override: Optional[str] = None
    if weather_override_raw is not None and str(weather_override_raw).strip():
        weather_override = _to_str(
            weather_override_raw, "weather_override"
        ).lower()
        if weather_override not in ALLOWED_WEATHERS:
            raise SchemaError(
                "Field 'weather_override' must be one of: clear, rain, unknown"
            )

    force_rain = (
        _to_bool(data.get("force_rain"), "force_rain")
        if data.get("force_rain") is not None
        else False
    )
    if force_rain and start_point is None:
        raise SchemaError("force_rain=true requires start_point")

    rain_ttl_min = (
        _to_int(data.get("rain_ttl_min"), "rain_ttl_min")
        if data.get("rain_ttl_min") is not None
        else _default_ttl("rain")
    )
    if rain_ttl_min < 0:
        raise SchemaError("Field 'rain_ttl_min' must be >= 0")

    force_traffic = (
        _to_bool(data.get("force_traffic"), "force_traffic")
        if data.get("force_traffic") is not None
        else False
    )
    if force_traffic and start_point is None:
        raise SchemaError("force_traffic=true requires start_point")

    traffic_factor = (
        _to_float(data.get("traffic_factor"), "traffic_factor")
        if data.get("traffic_factor") is not None
        else _default_traffic_factor()
    )
    if traffic_factor <= 0.0:
        raise SchemaError("Field 'traffic_factor' must be > 0")

    traffic_ttl_min = (
        _to_int(data.get("traffic_ttl_min"), "traffic_ttl_min")
        if data.get("traffic_ttl_min") is not None
        else _default_ttl("traffic")
    )
    if traffic_ttl_min < 0:
        raise SchemaError("Field 'traffic_ttl_min' must be >= 0")

    traffic_enabled = (
        _to_bool(data.get("traffic_enabled"), "traffic_enabled")
        if data.get("traffic_enabled") is not None
        else bool(getattr(config, "TRAFFIC_ENABLED", True))
    )

    traffic_override: Optional[float] = None
    if data.get("traffic_override") is not None:
        traffic_override = _to_float(
            data.get("traffic_override"), "traffic_override"
        )
        if traffic_override <= 0.0:
            raise SchemaError("Field 'traffic_override' must be > 0")

    region = _to_optional_str(data.get("region"), "region")

    seed = (
        _to_int(data.get("seed"), "seed")
        if data.get("seed") is not None
        else 42
    )

    return RouteRequest(
        region=region,
        budget=budget,
        time_limit=time_limit,
        transport=transport,
        preferences=_to_preferences(data.get("preferences")),
        mode=mode,
        algorithm=algorithm,
        start_point=start_point,
        start_time=start_time,
        start_weekday=start_weekday,
        with_children=with_children,
        accessibility_min=accessibility_min,
        current_season=current_season,
        weather_override=weather_override,
        force_rain=force_rain,
        rain_ttl_min=rain_ttl_min,
        force_traffic=force_traffic,
        traffic_factor=traffic_factor,
        traffic_ttl_min=traffic_ttl_min,
        traffic_enabled=traffic_enabled,
        traffic_override=traffic_override,
        seed=seed,
    )


def parse_replan_request(data: Any) -> ReplanRequest:
    if not isinstance(data, dict):
        raise SchemaError("Request body must be a JSON object")
    if data.get("current_position") is None:
        raise SchemaError("Field 'current_position' is required")
    base = parse_route_request(data)
    current_position = _parse_point(data.get("current_position"), "current_position")
    visited_ids = _to_int_list(data.get("visited_ids"), "visited_ids")
    replan_reason = _to_optional_str(data.get("replan_reason"), "replan_reason")
    return ReplanRequest(
        **vars(base),
        current_position=current_position,
        visited_ids=visited_ids,
        replan_reason=replan_reason,
    )


def parse_mark_visited_request(data: Any) -> MarkVisitedRequest:
    if not isinstance(data, dict):
        raise SchemaError("Request body must be a JSON object")
    if data.get("attraction_id") is None:
        raise SchemaError("Field 'attraction_id' is required")
    attraction_id = _to_int(data.get("attraction_id"), "attraction_id")
    if data.get("actual_arrival_time_min") is None:
        raise SchemaError("Field 'actual_arrival_time_min' is required")
    actual_arrival_time_min = _to_int(
        data.get("actual_arrival_time_min"), "actual_arrival_time_min"
    )
    if actual_arrival_time_min < 0:
        raise SchemaError("Field 'actual_arrival_time_min' must be >= 0")

    current_position: Optional[Tuple[float, float]] = None
    if data.get("current_position") is not None:
        current_position = _parse_point(
            data.get("current_position"), "current_position"
        )

    session_id = _to_optional_str(data.get("session_id"), "session_id")
    replan_if_late = (
        _to_bool(data.get("replan_if_late"), "replan_if_late")
        if data.get("replan_if_late") is not None
        else True
    )
    base_request: Optional[RouteRequest] = None
    if data.get("base_request") is not None:
        base_request = parse_route_request(data.get("base_request"))
    visited_ids = _to_int_list(data.get("visited_ids"), "visited_ids")

    return MarkVisitedRequest(
        attraction_id=attraction_id,
        actual_arrival_time_min=actual_arrival_time_min,
        current_position=current_position,
        session_id=session_id,
        replan_if_late=replan_if_late,
        base_request=base_request,
        visited_ids=visited_ids,
    )


def parse_trigger_request(data: Any) -> TriggerRequest:
    if not isinstance(data, dict):
        raise SchemaError("Request body must be a JSON object")
    if data.get("kind") is None:
        raise SchemaError("Field 'kind' is required")
    kind = _to_str(data.get("kind"), "kind").lower()
    if kind not in ALLOWED_TRIGGER_KINDS:
        raise SchemaError("Field 'kind' must be one of: rain, traffic, late")
    if data.get("position") is None:
        raise SchemaError("Field 'position' is required")
    position = _parse_point(data.get("position"), "position")
    if data.get("factor") is not None:
        factor = _to_float(data.get("factor"), "factor")
    else:
        factor = _default_traffic_factor()
    if factor <= 0.0:
        raise SchemaError("Field 'factor' must be > 0")
    if data.get("ttl_min") is not None:
        ttl_min = _to_int(data.get("ttl_min"), "ttl_min")
    else:
        ttl_min = _default_ttl("rain" if kind == "rain" else "traffic")
    if ttl_min < 0:
        raise SchemaError("Field 'ttl_min' must be >= 0")
    session_id = _to_optional_str(data.get("session_id"), "session_id")
    return TriggerRequest(
        kind=kind,
        position=position,
        factor=factor,
        ttl_min=ttl_min,
        session_id=session_id,
    )


def parse_experiment_request(data: Any) -> ExperimentRequest:
    if not isinstance(data, dict):
        raise SchemaError("Request body must be a JSON object")
    if data.get("base") is None:
        raise SchemaError("Field 'base' is required")
    base = parse_route_request(data.get("base"))
    raw_algorithms = data.get("algorithms")
    if not isinstance(raw_algorithms, list) or not raw_algorithms:
        raise SchemaError("Field 'algorithms' must be a non-empty list")
    algorithms: List[str] = []
    for index, item in enumerate(raw_algorithms):
        name = _to_str(item, f"algorithms[{index}]").lower()
        if not name:
            raise SchemaError(f"algorithms[{index}] must not be empty")
        algorithms.append(name)
    runs = (
        _to_int(data.get("runs"), "runs") if data.get("runs") is not None else 10
    )
    if runs <= 0:
        raise SchemaError("Field 'runs' must be > 0")
    if runs > 50:
        raise SchemaError("Field 'runs' must be <= 50")
    seeds: Optional[List[int]] = None
    if data.get("seeds") is not None:
        seeds = _to_int_list(data.get("seeds"), "seeds")
        if len(seeds) > 50:
            raise SchemaError("At most 50 seeds are allowed")
    return ExperimentRequest(
        base=base, algorithms=algorithms, runs=runs, seeds=seeds
    )


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


@dataclass
class RoutePoint:
    attraction_id: int
    name: str
    arrival_time: int
    arrival_clock: str
    visit_duration_min: float
    cost_rub: float
    leg_distance_km: float
    leg_duration_min: float
    leg_duration_effective_min: float
    S_effective: float
    category: str
    region: str


@dataclass
class RouteResponse:
    route: List[RoutePoint] = field(default_factory=list)
    n_visited: int = 0
    total_utility: float = 0.0
    total_time_min: float = 0.0
    total_time_limit_min: int = 0
    total_cost_rub: float = 0.0
    total_budget_rub: float = 0.0
    total_distance_km: float = 0.0
    feasible: bool = True
    violations: List[str] = field(default_factory=list)
    fitness: float = 0.0
    algorithm: str = ""
    elapsed_sec: float = 0.0
    iterations: int = 0
    history: List[float] = field(default_factory=list)
    weather: str = "clear"
    traffic_applied: bool = False
    replan_triggered: bool = False
    replan_reason: Optional[str] = None
    overrides_active: Dict[str, Any] = field(default_factory=dict)
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AlgorithmInfo:
    name: str
    description: str
    params: Dict[str, str]


@dataclass
class AlgorithmsResponse:
    algorithms: List[AlgorithmInfo] = field(default_factory=list)
    available_seeds: List[int] = field(default_factory=list)


@dataclass
class MarkVisitedResponse:
    visited_ids: List[int] = field(default_factory=list)
    deviation_min: int = 0
    replan_triggered: bool = False
    replan_reason: Optional[str] = None
    route: Optional[RouteResponse] = None


@dataclass
class TriggerResponse:
    kind: str
    expires_at: float
    overrides_active: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OverridesResponse:
    rain_points: List[List[float]] = field(default_factory=list)
    traffic_points: List[List[float]] = field(default_factory=list)


@dataclass
class ExperimentResponse:
    results: List[Dict[str, Any]] = field(default_factory=list)
    summary: List[Dict[str, Any]] = field(default_factory=list)


def to_dict(value: Any) -> Any:
    """Convert a response dataclass into JSON-friendly dictionaries/lists."""
    return asdict(value)


__all__ = [
    "ALLOWED_MODES",
    "ALLOWED_SEASONS",
    "ALLOWED_TRANSPORTS",
    "ALLOWED_TRIGGER_KINDS",
    "ALLOWED_WEATHERS",
    "AlgorithmInfo",
    "AlgorithmsResponse",
    "ExperimentRequest",
    "ExperimentResponse",
    "MarkVisitedRequest",
    "MarkVisitedResponse",
    "OverridesResponse",
    "ReplanRequest",
    "RoutePoint",
    "RouteRequest",
    "RouteResponse",
    "SchemaError",
    "TriggerRequest",
    "TriggerResponse",
    "parse_experiment_request",
    "parse_mark_visited_request",
    "parse_replan_request",
    "parse_route_request",
    "parse_trigger_request",
    "to_dict",
]
