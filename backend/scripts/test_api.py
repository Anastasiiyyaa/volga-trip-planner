"""Интеграционная проверка HTTP API этапа C (маршруты, погода, пробки, лаборатория).

По умолчанию скрипт поднимает Flask-приложение через ``app.create_app()`` и
использует встроенный ``test_client`` — отдельный сервер и интернет не нужны
(погода для детерминированности подменяется в памяти). При указании
``--base-url`` те же проверки выполняются по HTTP через стандартную библиотеку
``urllib`` против уже запущенного сервера.

Проверки 1–16:
  1. /api/route/optimize на пяти профилях (поля RouteResponse, meta, лимиты).
  2. /api/route/algorithms, валидация 400/422 и крайние случаи optimize.
  3. force_rain=true: сравнение clear/rain для rainy_family (K_weather).
  4. Traffic: утренний час хуже обеденного; traffic_enabled=false = baseline.
  5. /api/route/replan: исключение посещённых, старт из current_position.
  6. /api/lab/experiment: прогоны, summary, ошибки, роль researcher.
  7. /api/route/mark-visited: опоздание +5 мин — без перестроения.
  8. /api/route/mark-visited: опоздание +25 мин — перестроение time_deviation.
  9. /api/route/mark-visited: replan_if_late=false, раннее прибытие, no_plan, 400.
 10. /api/route/trigger rain: дождь влияет на маршрут, авто-реплана нет.
 11. /api/route/trigger traffic/late: пробка, перезапись, traffic_enabled=false.
 12. /api/route/overrides: снимок активных rain/traffic, совместное хранение, TTL=0.
 13. Юнит-проверка TrafficOverrides (core.traffic) без Flask и HTTP.
 14. Swagger UI /api/docs (200, text/html) и OpenAPI JSON /api/openapi.json
     (info.title/version, все пути, обязательные components.schemas, методы и 200).
 15. Валидация спецификации через openapi-spec-validator (если установлен;
     иначе warning и пропуск проверки).
 16. Закрытие /api/docs при APP_ROLE=tourist и API_DOCS_ENABLED=false (403/404)
     при доступном /api/openapi.json (в in-process режиме).

Скрипт печатает таблицу PASS/FAIL и завершается с кодом 0, только если прошли
все проверки.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

KAZAN_START_POINT: List[float] = [55.7963, 49.1088]
BASE_SEED = 42

PROFILE_NAMES = [
    "balanced_tourist",
    "budget_tourist",
    "express_tourist",
    "rainy_family",
    "foot_center",
]

REQUIRED_RESPONSE_KEYS = (
    "route",
    "n_visited",
    "total_utility",
    "total_time_min",
    "total_time_limit_min",
    "total_cost_rub",
    "total_budget_rub",
    "total_distance_km",
    "feasible",
    "violations",
    "fitness",
    "algorithm",
    "elapsed_sec",
    "iterations",
    "history",
    "weather",
    "traffic_applied",
    "replan_triggered",
    "replan_reason",
    "overrides_active",
    "meta",
)

REQUIRED_META_KEYS = (
    "algorithm",
    "elapsed_sec",
    "iterations",
    "traffic_enabled",
    "traffic_multiplier",
    "weather",
)

REQUIRED_ROUTE_POINT_KEYS = (
    "attraction_id",
    "name",
    "arrival_time",
    "arrival_clock",
    "visit_duration_min",
    "cost_rub",
    "leg_distance_km",
    "leg_duration_min",
    "leg_duration_effective_min",
    "S_effective",
    "category",
    "region",
)

NEW_ROUTE_ENDPOINTS = (
    ("post", "/api/route/optimize"),
    ("post", "/api/route/replan"),
    ("get", "/api/route/algorithms"),
    ("post", "/api/lab/experiment"),
    ("post", "/api/route/mark-visited"),
    ("post", "/api/route/trigger"),
    ("get", "/api/route/overrides"),
)

LEGACY_ENDPOINT_PATHS = (
    "/api/attractions",
    "/api/attractions/{attr_id}",
    "/api/routes",
    "/api/routes/{route_id}",
    "/api/civilizations",
    "/api/civilizations/{civ_id}",
    "/api/regions/{region_id}",
    "/api/comments",
    "/api/rate-answer",
    "/api/audio",
    "/api/question",
    "/api/nearby",
    "/api/generate-route",
    "/api/status",
)

REQUIRED_OPENAPI_SCHEMAS = (
    "RouteRequest",
    "ReplanRequest",
    "MarkVisitedRequest",
    "MarkVisitedResponse",
    "TriggerRequest",
    "TriggerResponse",
    "OverridesResponse",
    "RoutePoint",
    "RouteResponse",
    "AlgorithmInfo",
    "AlgorithmsResponse",
    "ExperimentRequest",
    "ExperimentResponse",
    "Attraction",
    "Route",
    "Civilization",
    "Region",
    "Comment",
    "RatingRequest",
    "ErrorResponse",
)


def ensure(condition: Any, message: str) -> None:
    """Raise ``AssertionError`` with a readable message when a check fails."""
    if not condition:
        raise AssertionError(message)


def approx_equal(left: float, right: float, tolerance: float = 1e-6) -> bool:
    return abs(float(left) - float(right)) <= tolerance


def build_profiles() -> Dict[str, Dict[str, Any]]:
    """Those five profiles from ``check_algos.py`` in HTTP request format."""
    return {
        "balanced_tourist": {
            "budget": 5000,
            "time_limit": 480,
            "mode": "balanced",
            "transport": "car",
            "start_point": list(KAZAN_START_POINT),
            "preferences": {
                "museums": 0.8,
                "ancient_sites": 0.6,
                "churches": 0.4,
            },
            "with_children": False,
            "accessibility_min": 0,
            "current_season": "s",
            "weather_override": "clear",
            "seed": BASE_SEED,
            "start_time": 540,
            "start_weekday": 0,
        },
        "budget_tourist": {
            "budget": 1000,
            "time_limit": 480,
            "mode": "budget",
            "transport": "car",
            "start_point": list(KAZAN_START_POINT),
            "preferences": {"ancient_sites": 0.7, "kurgans": 0.5},
            "with_children": False,
            "accessibility_min": 0,
            "current_season": "s",
            "weather_override": "clear",
            "seed": BASE_SEED,
            "start_time": 540,
            "start_weekday": 0,
        },
        "express_tourist": {
            "budget": 10000,
            "time_limit": 240,
            "mode": "express",
            "transport": "car",
            "start_point": list(KAZAN_START_POINT),
            "preferences": {"museums": 1.0, "fortresses": 0.8},
            "with_children": False,
            "accessibility_min": 0,
            "current_season": "s",
            "weather_override": "clear",
            "seed": BASE_SEED,
            "start_time": 540,
            "start_weekday": 0,
        },
        "rainy_family": {
            "budget": 5000,
            "time_limit": 360,
            "mode": "balanced",
            "transport": "car",
            "start_point": list(KAZAN_START_POINT),
            "preferences": {"museums": 1.0, "churches": 0.6},
            "with_children": True,
            "accessibility_min": 1,
            "current_season": "s",
            "weather_override": "rain",
            "seed": BASE_SEED,
            "start_time": 540,
            "start_weekday": 0,
        },
        "foot_center": {
            "budget": 3000,
            "time_limit": 180,
            "mode": "express",
            "transport": "car",
            "start_point": list(KAZAN_START_POINT),
            "preferences": {
                "museums": 0.9,
                "walking_street": 0.7,
                "churches": 0.5,
            },
            "with_children": False,
            "accessibility_min": 0,
            "current_season": "s",
            "weather_override": "clear",
            "seed": BASE_SEED,
            "start_time": 540,
            "start_weekday": 0,
        },
    }


class ApiClient:
    """Small JSON client: in-process Flask test client or real HTTP."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        flask_client: Any = None,
        services: Any = None,
    ) -> None:
        self.base_url = base_url.rstrip("/") if base_url else None
        self.flask_client = flask_client
        self.services = services

    def request(
        self, method: str, path: str, payload: Optional[Dict[str, Any]] = None
    ) -> Tuple[int, Any]:
        if self.flask_client is not None:
            if method.upper() == "GET":
                response = self.flask_client.get(path)
            else:
                response = self.flask_client.post(path, json=payload or {})
            body = response.get_json(silent=True)
            if not isinstance(body, (dict, list)):
                body = {}
            return int(response.status_code), body

        assert self.base_url is not None
        url = f"{self.base_url}{path}"
        data: Optional[bytes] = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            url, data=data, method=method.upper(), headers=headers
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                status = int(response.status)
                raw = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            status = int(exc.code)
            raw = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            body = {"raw": raw}
        return status, body

    def get_raw(self, path: str) -> Tuple[int, str, str]:
        """GET a path and return ``(status, content_type, text)`` for HTML/JSON."""
        if self.flask_client is not None:
            response = self.flask_client.get(path)
            content_type = str(response.headers.get("Content-Type", ""))
            text = response.get_data(as_text=True)
            return int(response.status_code), content_type, text

        assert self.base_url is not None
        url = f"{self.base_url}{path}"
        request = urllib.request.Request(
            url, method="GET", headers={"Accept": "*/*"}
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                status = int(response.status)
                content_type = str(response.headers.get("Content-Type", ""))
                text = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            status = int(exc.code)
            content_type = (
                str(exc.headers.get("Content-Type", "")) if exc.headers else ""
            )
            text = exc.read().decode("utf-8", errors="replace")
        return status, content_type, text

    def get(self, path: str) -> Tuple[int, Any]:
        return self.request("GET", path)

    def post(
        self, path: str, payload: Optional[Dict[str, Any]] = None
    ) -> Tuple[int, Any]:
        return self.request("POST", path, payload if payload is not None else {})


class CheckContext:
    """Shared state for checks (API client, profiles, attractions, services)."""

    def __init__(
        self,
        api: ApiClient,
        services: Any,
        profiles: Dict[str, Dict[str, Any]],
        attractions: Dict[int, Any],
    ) -> None:
        self.api = api
        self.services = services
        self.profiles = profiles
        self.attractions = attractions
        self.balanced_ids: List[int] = []

    def post(
        self, path: str, payload: Optional[Dict[str, Any]] = None
    ) -> Tuple[int, Any]:
        return self.api.post(path, payload)

    def get(self, path: str) -> Tuple[int, Any]:
        return self.api.get(path)


def reset_overrides(ctx: CheckContext) -> None:
    """Clear manual overrides (directly in-process or TTL=0 triggers over HTTP)."""
    if ctx.services is not None:
        ctx.services.overrides.clear()
        ctx.services.weather.clear_cache()
        return
    # Remote server has no "clear" endpoint: entries with TTL=0 expire at once
    # and are removed by sweep() on the next access / GET /overrides.
    ctx.post(
        "/api/route/trigger",
        {"kind": "rain", "position": list(KAZAN_START_POINT), "ttl_min": 0},
    )
    ctx.post(
        "/api/route/trigger",
        {
            "kind": "traffic",
            "position": list(KAZAN_START_POINT),
            "factor": 1.0,
            "ttl_min": 0,
        },
    )


# ---------------------------------------------------------------------------
# Checks 1–13
# ---------------------------------------------------------------------------


def check_01_profiles(ctx: CheckContext) -> str:
    """1. /api/route/optimize: пять профилей, поля RouteResponse и meta."""
    details: List[str] = []
    for name in PROFILE_NAMES:
        payload = copy.deepcopy(ctx.profiles[name])
        status, body = ctx.post("/api/route/optimize", payload)
        ensure(status == 200, f"{name}: HTTP {status}: {body}")
        for key in REQUIRED_RESPONSE_KEYS:
            ensure(key in body, f"{name}: в ответе нет поля '{key}'")
        for key in REQUIRED_META_KEYS:
            ensure(key in body["meta"], f"{name}: в meta нет поля '{key}'")
        ensure(body["feasible"] is True, f"{name}: маршрут недопустим: {body['violations']}")
        ensure(body["algorithm"] == "greedy", f"{name}: algorithm={body['algorithm']}")
        ensure(body["weather"] == payload["weather_override"], f"{name}: weather={body['weather']}")
        ensure(body["traffic_applied"] is True, f"{name}: traffic_applied != true")
        ensure(
            body["total_time_limit_min"] == int(payload["time_limit"]),
            f"{name}: total_time_limit_min={body['total_time_limit_min']}",
        )
        ensure(
            body["total_time_min"] <= float(payload["time_limit"]) + 1e-6,
            f"{name}: время {body['total_time_min']} > лимита {payload['time_limit']}",
        )
        ensure(
            body["total_cost_rub"] <= float(payload["budget"]) + 1e-6,
            f"{name}: стоимость {body['total_cost_rub']} > бюджета {payload['budget']}",
        )
        ensure(body["n_visited"] >= 1, f"{name}: пустой маршрут")
        ensure(
            len(body["route"]) == body["n_visited"],
            f"{name}: len(route) != n_visited",
        )
        ensure(
            isinstance(body["meta"]["traffic_multiplier"], (int, float)),
            f"{name}: meta.traffic_multiplier не число",
        )
        for point in body["route"]:
            for key in REQUIRED_ROUTE_POINT_KEYS:
                ensure(key in point, f"{name}: в точке маршрута нет поля '{key}'")
        if name == "rainy_family":
            for point in body["route"]:
                attraction = ctx.attractions[point["attraction_id"]]
                ensure(
                    attraction.family_friendly,
                    f"rainy_family: объект {attraction.id} не family_friendly",
                )
                ensure(
                    attraction.accessibility >= int(payload["accessibility_min"]),
                    f"rainy_family: объект {attraction.id} accessibility<{payload['accessibility_min']}",
                )
        if name == "balanced_tourist":
            ctx.balanced_ids = [int(p["attraction_id"]) for p in body["route"]]
        details.append(
            f"{name}: n={body['n_visited']}, fit={body['fitness']:.4f}, "
            f"t={body['total_time_min']:.1f}"
        )
    return "; ".join(details)


def check_02_algorithms_and_validation(ctx: CheckContext) -> str:
    """2. /api/route/algorithms, валидация 400/422 и крайние случаи optimize."""
    status, algorithms = ctx.get("/api/route/algorithms")
    ensure(status == 200, f"/algorithms: HTTP {status}: {algorithms}")
    by_name = {item.get("name"): item for item in algorithms.get("algorithms", [])}
    ensure(
        {"greedy", "random_search"}.issubset(set(by_name)),
        f"/algorithms: получены {sorted(by_name)}",
    )
    for name in ("greedy", "random_search"):
        ensure(
            isinstance(by_name[name].get("description"), str)
            and by_name[name]["description"].strip(),
            f"/algorithms: пустое описание у {name}",
        )
        ensure(
            isinstance(by_name[name].get("params"), dict),
            f"/algorithms: params у {name} не объект",
        )

    base = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base["weather_override"] = "clear"

    # 400: некорректный бюджет / лимит времени.
    status, body = ctx.post("/api/route/optimize", {**base, "budget": -1})
    ensure(status == 400 and "error" in body, f"budget=-1: HTTP {status}: {body}")
    status, body = ctx.post("/api/route/optimize", {**base, "time_limit": 0})
    ensure(status == 400 and "error" in body, f"time_limit=0: HTTP {status}: {body}")

    # 422: неизвестный алгоритм со списком доступных.
    status, body = ctx.post("/api/route/optimize", {**base, "algorithm": "nope"})
    ensure(status == 422, f"unknown algorithm: HTTP {status}: {body}")
    available = body.get("available") or body.get("available_algorithms") or []
    ensure(
        {"greedy", "random_search"}.issubset(set(available)),
        f"422: available={available}",
    )

    # 400: force_rain / force_traffic без start_point.
    no_start = copy.deepcopy(base)
    no_start.pop("start_point", None)
    status, body = ctx.post("/api/route/optimize", {**no_start, "force_rain": True})
    ensure(status == 400, f"force_rain без start_point: HTTP {status}: {body}")
    status, body = ctx.post("/api/route/optimize", {**no_start, "force_traffic": True})
    ensure(status == 400, f"force_traffic без start_point: HTTP {status}: {body}")

    # budget=0: только бесплатные объекты.
    status, body = ctx.post("/api/route/optimize", {**base, "budget": 0})
    ensure(status == 200, f"budget=0: HTTP {status}: {body}")
    ensure(body["feasible"] is True, f"budget=0: недопустим: {body['violations']}")
    ensure(body["total_cost_rub"] == 0.0, f"budget=0: cost={body['total_cost_rub']}")
    ensure(
        all(point["cost_rub"] == 0.0 for point in body["route"]),
        "budget=0: в маршруте есть платный объект",
    )

    # Крошечный лимит времени: 200, пустой допустимый маршрут.
    status, body = ctx.post("/api/route/optimize", {**base, "time_limit": 1})
    ensure(status == 200, f"time_limit=1: HTTP {status}: {body}")
    ensure(body["feasible"] is True, f"time_limit=1: недопустим: {body['violations']}")
    ensure(body["n_visited"] == 0 and body["route"] == [], f"time_limit=1: {body['n_visited']} объектов")

    # unknown weather трактуется как clear.
    status, clear = ctx.post(
        "/api/route/optimize", {**base, "weather_override": "clear"}
    )
    ensure(status == 200, f"weather=clear: HTTP {status}: {clear}")
    status, unknown = ctx.post(
        "/api/route/optimize", {**base, "weather_override": "unknown"}
    )
    ensure(status == 200, f"weather=unknown: HTTP {status}: {unknown}")
    ensure(unknown["weather"] == "unknown", f"weather={unknown['weather']}")
    clear_ids = [p["attraction_id"] for p in clear["route"]]
    unknown_ids = [p["attraction_id"] for p in unknown["route"]]
    ensure(clear_ids == unknown_ids, "unknown weather изменил маршрут относительно clear")
    ensure(approx_equal(clear["fitness"], unknown["fitness"], 1e-9), "unknown fitness != clear fitness")

    # В тестовом клиенте дополнительно проверяем сетевую ошибку -> unknown.
    network_note = ""
    if ctx.services is not None:
        weather = ctx.services.weather
        original_fetch = weather._fetch_open_meteo
        ctx.services.overrides.clear()
        weather.clear_cache()

        def _offline(lat: float, lon: float) -> Dict[str, Any]:
            raise OSError("offline simulated by test_api.py")

        try:
            weather._fetch_open_meteo = _offline
            payload = copy.deepcopy(base)
            payload.pop("weather_override", None)
            status, offline_body = ctx.post("/api/route/optimize", payload)
            ensure(status == 200, f"offline weather: HTTP {status}: {offline_body}")
            ensure(offline_body["weather"] == "unknown", f"offline weather={offline_body['weather']}")
            ensure(
                [p["attraction_id"] for p in offline_body["route"]] == clear_ids,
                "сетевая ошибка погоды изменила маршрут относительно clear",
            )
            network_note = "; сетевая ошибка -> unknown"
        finally:
            weather._fetch_open_meteo = original_fetch
            weather.clear_cache()
            ctx.services.overrides.clear()

    return (
        "greedy/random_search; 400/422; budget=0; time_limit=1; "
        f"unknown weather = clear{network_note}"
    )


def check_03_force_rain(ctx: CheckContext) -> str:
    """3. force_rain=true: сравнение clear/rain для rainy_family."""
    from core.utility import weather_coefficient

    payload = copy.deepcopy(ctx.profiles["rainy_family"])
    payload["weather_override"] = "clear"
    status, clear = ctx.post("/api/route/optimize", payload)
    ensure(status == 200, f"rainy clear: HTTP {status}: {clear}")
    ensure(clear["weather"] == "clear", f"rainy clear weather={clear['weather']}")

    rain_payload = copy.deepcopy(payload)
    rain_payload["force_rain"] = True
    # TTL=0 чтобы не оставлять override в хранилище (важно для --base-url).
    rain_payload["rain_ttl_min"] = 0
    status, rain = ctx.post("/api/route/optimize", rain_payload)
    ensure(status == 200, f"force_rain: HTTP {status}: {rain}")
    ensure(rain["weather"] == "rain", f"force_rain weather={rain['weather']}")
    ensure(rain["feasible"] is True, f"force_rain недопустим: {rain['violations']}")

    clear_by_id = {int(p["attraction_id"]): p for p in clear["route"]}
    rain_by_id = {int(p["attraction_id"]): p for p in rain["route"]}
    shared = sorted(set(clear_by_id) & set(rain_by_id))
    ensure(shared, "clear и rain маршруты не имеют общих объектов")
    for attraction_id in shared:
        attraction = ctx.attractions[attraction_id]
        coefficient = weather_coefficient("rain", attraction.indoor)
        expected = clear_by_id[attraction_id]["S_effective"] * coefficient
        actual = rain_by_id[attraction_id]["S_effective"]
        ensure(
            abs(actual - expected) <= 1e-6,
            f"объект {attraction_id} (indoor={attraction.indoor}): "
            f"rain S={actual}, ожидалось {expected} (K_weather={coefficient})",
        )
    return (
        f"clear n={clear['n_visited']} weather={clear['weather']}; "
        f"rain n={rain['n_visited']} weather={rain['weather']}; "
        f"общих объектов {len(shared)}, K_weather подтверждён"
    )


def check_04_traffic(ctx: CheckContext) -> str:
    """4. Traffic: утро хуже обеда; traffic_enabled=false даёт baseline."""
    import config
    from core.constraints import ConstraintChecker
    from core.models import Route, UserProfile
    from core.objective import ObjectiveFunction
    from core.problem import build_problem_from_csv
    from core.route_evaluator import RouteEvaluator
    from core.traffic import TrafficModel, apply_traffic
    from core.utility import UtilityCalculator

    profile = UserProfile(
        budget=5000,
        time_limit=480,
        transport="car",
        mode="balanced",
        start_point=(KAZAN_START_POINT[0], KAZAN_START_POINT[1]),
        interests={"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
        with_children=False,
        accessibility_min=0,
        current_season="s",
        weather="clear",
        start_time=540,
        start_weekday=0,
    )
    base_problem = build_problem_from_csv(
        config.ATTRACTIONS_CSV, profile, matrices_dir=config.OSRM_MATRICES_DIR
    )
    attractions = base_problem.attractions
    base_graph = base_problem.graph
    known_ids = {int(a.id) for a in attractions}

    ids = [aid for aid in ctx.balanced_ids if aid in known_ids]
    if len(ids) < 2:
        fallback = [124, 131, 132, 130, 109]
        if all(aid in known_ids for aid in fallback):
            ids = fallback
        else:
            ids = [int(a.id) for a in attractions[:5]]
    ensure(len(ids) >= 2, "недостаточно объектов для фиксированного маршрута")

    base_durations = [row[:] for row in base_graph.duration_matrix]
    model = TrafficModel()
    morning = apply_traffic(base_graph, model, None, 540, 0)  # 09:00, понедельник
    lunch = apply_traffic(base_graph, model, None, 840, 0)  # 14:00, понедельник
    ensure(
        base_graph.duration_matrix == base_durations,
        "apply_traffic изменил исходный граф",
    )
    ensure(
        morning.distance_matrix == base_graph.distance_matrix,
        "apply_traffic изменил физические расстояния",
    )
    ensure(
        morning.duration_matrix is not base_graph.duration_matrix,
        "apply_traffic вернул тот же список duration_matrix",
    )

    def evaluate(graph: Any) -> Any:
        utility = UtilityCalculator(attractions, profile)
        objective = ObjectiveFunction(profile, utility, graph, attractions)
        checker = ConstraintChecker(
            profile,
            graph,
            attractions,
            utility,
            objective,
            strict_hours=base_problem.checker.strict_hours,
        )
        evaluator = RouteEvaluator(objective, checker, graph, attractions)
        return evaluator.evaluate(Route(attraction_ids=list(ids)))

    base_route = evaluate(base_graph)
    morning_route = evaluate(morning)
    lunch_route = evaluate(lunch)
    ensure(
        morning_route.total_time > lunch_route.total_time + 1e-9,
        f"утро {morning_route.total_time:.4f} <= обед {lunch_route.total_time:.4f}",
    )
    ensure(
        morning_route.total_time > base_route.total_time + 1e-9,
        f"утро {morning_route.total_time:.4f} <= base {base_route.total_time:.4f}",
    )

    base_payload = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base_payload["weather_override"] = "clear"

    # traffic_enabled=false: эффективные плечи равны базовым.
    disabled_payload = copy.deepcopy(base_payload)
    disabled_payload["traffic_enabled"] = False
    status, disabled = ctx.post("/api/route/optimize", disabled_payload)
    ensure(status == 200, f"traffic_enabled=false: HTTP {status}: {disabled}")
    ensure(disabled["traffic_applied"] is False, "traffic_enabled=false: traffic_applied != false")
    ensure(disabled["meta"].get("traffic_enabled") is False, "meta.traffic_enabled != false")
    ensure(disabled["feasible"] is True, f"traffic_enabled=false недопустим: {disabled['violations']}")
    for point in disabled["route"]:
        ensure(
            abs(point["leg_duration_effective_min"] - point["leg_duration_min"]) <= 1e-9,
            f"traffic_enabled=false: плечо {point['attraction_id']} изменилось",
        )
    expected_total = sum(
        point["leg_duration_min"] + point["visit_duration_min"]
        for point in disabled["route"]
    )
    ensure(
        abs(disabled["total_time_min"] - expected_total) <= 1e-5,
        f"traffic_enabled=false: total_time={disabled['total_time_min']}, "
        f"сумма базовых={expected_total}",
    )

    # traffic_enabled=true: эффективные плечи не короче базовых.
    status, enabled = ctx.post("/api/route/optimize", base_payload)
    ensure(status == 200, f"traffic_enabled=true: HTTP {status}: {enabled}")
    ensure(enabled["traffic_applied"] is True, "traffic_enabled=true: traffic_applied != true")
    ensure(enabled["meta"].get("traffic_enabled") is True, "meta.traffic_enabled != true")
    ensure(
        enabled["meta"].get("traffic_multiplier", 0.0) > 0.0,
        "meta.traffic_multiplier отсутствует или <= 0",
    )
    for point in enabled["route"]:
        ensure(
            point["leg_duration_effective_min"] >= point["leg_duration_min"] - 1e-9,
            f"traffic: эффективное плечо {point['attraction_id']} короче базового",
        )
    return (
        f"core: утро {morning_route.total_time:.2f} > обед {lunch_route.total_time:.2f}; "
        f"traffic_enabled=false baseline {disabled['n_visited']} объектов, "
        f"t={disabled['total_time_min']:.1f}"
    )


def check_05_replan(ctx: CheckContext) -> str:
    """5. /api/route/replan: исключает visited_ids и стартует из current_position."""
    from core.graph import haversine_km

    base = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base["weather_override"] = "clear"
    status, plan = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"optimize: HTTP {status}: {plan}")
    route = plan["route"]
    ensure(len(route) >= 3, f"в плане только {len(route)} объектов")

    visited = [int(route[0]["attraction_id"]), int(route[1]["attraction_id"])]
    second = ctx.attractions[visited[1]]
    current = [second.lat, second.lon]

    payload = copy.deepcopy(base)
    payload["current_position"] = current
    payload["visited_ids"] = visited
    status, body = ctx.post("/api/route/replan", payload)
    ensure(status == 200, f"replan: HTTP {status}: {body}")
    ensure(body["replan_triggered"] is True, "replan_triggered != true")
    ensure(body["replan_reason"] == "manual", f"replan_reason={body['replan_reason']}")
    ensure(body["feasible"] is True, f"replan недопустим: {body['violations']}")
    new_ids = [int(p["attraction_id"]) for p in body["route"]]
    ensure(len(new_ids) >= 1, "replan вернул пустой маршрут")
    ensure(not (set(new_ids) & set(visited)), f"replan включил посещённые: {visited}")

    meta = body["meta"]
    ensure(meta.get("replan") is True, "meta.replan != true")
    ensure(meta.get("visited_ids") == visited, f"meta.visited_ids={meta.get('visited_ids')}")
    ensure(meta.get("replan_reason") == "manual", f"meta.replan_reason={meta.get('replan_reason')}")
    meta_position = meta.get("current_position") or []
    ensure(
        len(meta_position) == 2
        and approx_equal(meta_position[0], current[0], 1e-9)
        and approx_equal(meta_position[1], current[1], 1e-9),
        f"meta.current_position={meta_position}",
    )

    first = body["route"][0]
    first_attraction = ctx.attractions[int(first["attraction_id"])]
    expected_distance = haversine_km(
        current[0], current[1], first_attraction.lat, first_attraction.lon
    )
    ensure(
        abs(first["leg_distance_km"] - expected_distance) <= 1e-6,
        f"первое плечо {first['leg_distance_km']} != Haversine от current_position "
        f"{expected_distance}",
    )

    missing = copy.deepcopy(base)
    status, error = ctx.post("/api/route/replan", missing)
    ensure(status == 400, f"replan без current_position: HTTP {status}: {error}")
    return (
        f"исключены {visited}, осталось {len(new_ids)} объектов; "
        f"первое плечо {first['leg_distance_km']:.3f} км от current_position"
    )


def check_06_lab_experiment(ctx: CheckContext) -> str:
    """6. /api/lab/experiment: прогоны, summary, ошибки и роль researcher."""
    import config

    base = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base["weather_override"] = "clear"
    payload = {
        "base": base,
        "algorithms": ["greedy", "random_search"],
        "runs": 2,
    }
    started = time.perf_counter()
    status, body = ctx.post("/api/lab/experiment", payload)
    elapsed = time.perf_counter() - started
    ensure(status == 200, f"experiment: HTTP {status}: {body}")
    ensure(len(body.get("results", [])) == 4, f"results={len(body.get('results', []))}")
    ensure(len(body.get("summary", [])) == 2, f"summary={len(body.get('summary', []))}")

    result_keys = {
        "algorithm",
        "seed",
        "fitness",
        "feasible",
        "n_visited",
        "elapsed_sec",
        "iterations",
    }
    for item in body["results"]:
        ensure(result_keys.issubset(set(item)), f"в result нет полей: {item}")
        if item["algorithm"] == "greedy":
            ensure(item["feasible"] is True, f"greedy run seed={item['seed']} недопустим")

    greedy_seeds = sorted(
        int(item["seed"]) for item in body["results"] if item["algorithm"] == "greedy"
    )
    ensure(
        greedy_seeds == [int(base["seed"]), int(base["seed"]) + 1],
        f"seeds={greedy_seeds}",
    )

    summary = {item["algorithm"]: item for item in body["summary"]}
    ensure({"greedy", "random_search"}.issubset(set(summary)), f"summary={summary.keys()}")
    summary_keys = {
        "mean_fitness",
        "std_fitness",
        "best_fitness",
        "mean_n_visited",
        "mean_elapsed_sec",
        "feasibility_rate",
    }
    for name in ("greedy", "random_search"):
        ensure(summary_keys.issubset(set(summary[name])), f"summary[{name}] без полей")
    ensure(
        summary["greedy"]["mean_fitness"] > summary["random_search"]["mean_fitness"],
        f"greedy {summary['greedy']['mean_fitness']} <= random_search "
        f"{summary['random_search']['mean_fitness']}",
    )
    ensure(
        summary["greedy"]["feasibility_rate"] == 1.0,
        f"greedy feasibility_rate={summary['greedy']['feasibility_rate']}",
    )

    # Неизвестный алгоритм -> 422 со списком доступных.
    status, error = ctx.post(
        "/api/lab/experiment",
        {"base": base, "algorithms": ["greedy", "nope"], "runs": 1},
    )
    ensure(status == 422, f"experiment unknown alg: HTTP {status}: {error}")
    available = error.get("available") or error.get("available_algorithms") or []
    ensure("greedy" in available, f"422: available={available}")

    # runs > 50 -> 400.
    status, error = ctx.post(
        "/api/lab/experiment",
        {"base": base, "algorithms": ["greedy"], "runs": 51},
    )
    ensure(status == 400, f"experiment runs=51: HTTP {status}: {error}")

    # Роль не researcher -> 403 (проверяем в тестовом клиенте).
    role_note = ""
    if ctx.services is not None:
        previous_role = getattr(config, "APP_ROLE", "researcher")
        try:
            config.APP_ROLE = "tourist"
            status, error = ctx.post(
                "/api/lab/experiment",
                {"base": base, "algorithms": ["greedy"], "runs": 1},
            )
            ensure(status == 403, f"experiment role=tourist: HTTP {status}: {error}")
            role_note = "; роль tourist -> 403"
        finally:
            config.APP_ROLE = previous_role

    return (
        f"4 прогона за {elapsed:.2f}с; greedy mean {summary['greedy']['mean_fitness']:.4f} > "
        f"random_search {summary['random_search']['mean_fitness']:.4f}{role_note}"
    )


def check_07_mark_within_threshold(ctx: CheckContext) -> str:
    """7. mark-visited: отклонение +5 мин (<= порога) не перестраивает маршрут."""
    base = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base["weather_override"] = "clear"
    status, plan = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"optimize: HTTP {status}: {plan}")
    ensure(plan["route"], "пустой план")
    first = plan["route"][0]
    attraction_id = int(first["attraction_id"])
    planned = int(first["arrival_time"])
    attraction = ctx.attractions[attraction_id]

    status, body = ctx.post(
        "/api/route/mark-visited",
        {
            "attraction_id": attraction_id,
            "actual_arrival_time_min": planned + 5,
            "current_position": [attraction.lat, attraction.lon],
        },
    )
    ensure(status == 200, f"mark-visited +5: HTTP {status}: {body}")
    ensure(body["deviation_min"] == 5, f"deviation_min={body['deviation_min']}")
    ensure(body["replan_triggered"] is False, "replan_triggered != false при +5")
    ensure(body["route"] is None, "route должен быть None без перестроения")
    ensure(attraction_id in body["visited_ids"], f"visited_ids={body['visited_ids']}")
    ensure(body.get("replan_reason") in (None, ""), f"replan_reason={body.get('replan_reason')}")
    return f"объект {attraction_id}: отклонение +5, replan_triggered=false"


def check_08_mark_late_replan(ctx: CheckContext) -> str:
    """8. mark-visited: опоздание +25 мин перестраивает маршрут (time_deviation)."""
    from core.graph import haversine_km

    base = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base["weather_override"] = "clear"
    status, plan = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"optimize: HTTP {status}: {plan}")
    route = plan["route"]
    ensure(len(route) >= 2, f"в плане только {len(route)} объектов")
    first = route[0]
    second = route[1]
    attraction_id = int(first["attraction_id"])
    planned = int(first["arrival_time"])
    second_attraction = ctx.attractions[int(second["attraction_id"])]
    current = [second_attraction.lat, second_attraction.lon]

    status, body = ctx.post(
        "/api/route/mark-visited",
        {
            "attraction_id": attraction_id,
            "actual_arrival_time_min": planned + 25,
            "current_position": current,
            "replan_if_late": True,
            "base_request": copy.deepcopy(base),
        },
    )
    ensure(status == 200, f"mark-visited +25: HTTP {status}: {body}")
    ensure(body["deviation_min"] == 25, f"deviation_min={body['deviation_min']}")
    ensure(body["replan_triggered"] is True, "replan_triggered != true при +25")
    ensure(body["replan_reason"] == "time_deviation", f"replan_reason={body['replan_reason']}")
    ensure(body["route"] is not None, "route отсутствует при перестроении")
    ensure(attraction_id in body["visited_ids"], f"visited_ids={body['visited_ids']}")

    new_route = body["route"]
    ensure(new_route["replan_triggered"] is True, "route.replan_triggered != true")
    ensure(
        new_route["replan_reason"] == "time_deviation",
        f"route.replan_reason={new_route['replan_reason']}",
    )
    new_ids = [int(p["attraction_id"]) for p in new_route["route"]]
    ensure(len(new_ids) >= 1, "перестроенный маршрут пуст")
    ensure(attraction_id not in new_ids, f"посещённый объект {attraction_id} остался в маршруте")
    meta = new_route["meta"]
    ensure(meta.get("replan") is True, "meta.replan != true")
    ensure(meta.get("replan_reason") == "time_deviation", f"meta.replan_reason={meta.get('replan_reason')}")
    ensure(
        meta.get("visited_ids") == body["visited_ids"],
        f"meta.visited_ids={meta.get('visited_ids')} != {body['visited_ids']}",
    )

    first_new = new_route["route"][0]
    first_new_attraction = ctx.attractions[int(first_new["attraction_id"])]
    expected_distance = haversine_km(
        current[0], current[1], first_new_attraction.lat, first_new_attraction.lon
    )
    ensure(
        abs(first_new["leg_distance_km"] - expected_distance) <= 1e-6,
        f"первое плечо {first_new['leg_distance_km']} != Haversine {expected_distance}",
    )
    return (
        f"отклонение +25, перестроен маршрут из {len(new_ids)} объектов; "
        f"исключён {attraction_id}, причина time_deviation"
    )


def check_09_mark_other_cases(ctx: CheckContext) -> str:
    """9. mark-visited: replan_if_late=false, раннее прибытие, no_plan, 400."""
    base = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base["weather_override"] = "clear"
    status, plan = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"optimize: HTTP {status}: {plan}")
    ensure(plan["route"], "пустой план")
    first = plan["route"][0]
    attraction_id = int(first["attraction_id"])
    planned = int(first["arrival_time"])
    attraction = ctx.attractions[attraction_id]

    # replan_if_late=false: опоздание +30 не перестраивает маршрут.
    status, body = ctx.post(
        "/api/route/mark-visited",
        {
            "attraction_id": attraction_id,
            "actual_arrival_time_min": planned + 30,
            "current_position": [attraction.lat, attraction.lon],
            "replan_if_late": False,
            "base_request": copy.deepcopy(base),
        },
    )
    ensure(status == 200, f"replan_if_late=false: HTTP {status}: {body}")
    ensure(body["deviation_min"] == 30, f"deviation_min={body['deviation_min']}")
    ensure(body["replan_triggered"] is False, "replan_if_late=false: перестроение произошло")
    ensure(body["route"] is None, "replan_if_late=false: route должен быть None")

    # Раннее прибытие (отрицательное отклонение) не перестраивает маршрут.
    status, plan2 = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"optimize: HTTP {status}: {plan2}")
    target = None
    for point in plan2["route"]:
        if int(point["arrival_time"]) >= 10:
            target = point
            break
    if target is None:
        target = plan2["route"][-1]
    target_id = int(target["attraction_id"])
    target_planned = int(target["arrival_time"])
    target_attraction = ctx.attractions[target_id]
    early_actual = max(target_planned - 10, 0)
    status, body = ctx.post(
        "/api/route/mark-visited",
        {
            "attraction_id": target_id,
            "actual_arrival_time_min": early_actual,
            "current_position": [target_attraction.lat, target_attraction.lon],
            "replan_if_late": True,
            "base_request": copy.deepcopy(base),
        },
    )
    ensure(status == 200, f"early arrival: HTTP {status}: {body}")
    expected_deviation = early_actual - target_planned
    ensure(body["deviation_min"] == expected_deviation, f"deviation_min={body['deviation_min']}")
    ensure(body["replan_triggered"] is False, "раннее прибытие вызвало перестроение")
    ensure(body["route"] is None, "раннее прибытие: route должен быть None")

    # Неизвестный объект и отрицательное время -> 400.
    status, error = ctx.post(
        "/api/route/mark-visited",
        {
            "attraction_id": 999999,
            "actual_arrival_time_min": 10,
            "current_position": list(KAZAN_START_POINT),
        },
    )
    ensure(status == 400, f"неизвестный attraction_id: HTTP {status}: {error}")
    status, error = ctx.post(
        "/api/route/mark-visited",
        {
            "attraction_id": attraction_id,
            "actual_arrival_time_min": -5,
            "current_position": list(KAZAN_START_POINT),
        },
    )
    ensure(status == 400, f"отрицательное время: HTTP {status}: {error}")

    # Без активного плана -> no_plan (в тестовом клиенте).
    no_plan_note = ""
    if ctx.services is not None:
        ctx.services.route_optimizer._last_plan = None
        status, body = ctx.post(
            "/api/route/mark-visited",
            {
                "attraction_id": attraction_id,
                "actual_arrival_time_min": 100,
                "current_position": list(KAZAN_START_POINT),
            },
        )
        ensure(status == 200, f"no_plan: HTTP {status}: {body}")
        ensure(body["deviation_min"] == 0, f"no_plan deviation_min={body['deviation_min']}")
        ensure(body["replan_triggered"] is False, "no_plan: перестроение произошло")
        ensure(body["replan_reason"] == "no_plan", f"no_plan replan_reason={body['replan_reason']}")
        ensure(body["route"] is None, "no_plan: route должен быть None")
        no_plan_note = "; no_plan"

    return (
        f"replan_if_late=false (+30) без перестроения; раннее прибытие "
        f"({expected_deviation:+d}) без перестроения; 400 на неверный id/время{no_plan_note}"
    )


def check_10_rain_trigger(ctx: CheckContext) -> str:
    """10. /api/route/trigger rain: погода rain, override активен, авто-реплана нет."""
    reset_overrides(ctx)

    clear_payload = copy.deepcopy(ctx.profiles["rainy_family"])
    clear_payload["weather_override"] = "clear"
    status, before = ctx.post("/api/route/optimize", clear_payload)
    ensure(status == 200, f"rainy clear: HTTP {status}: {before}")
    ensure(before["weather"] == "clear", f"before weather={before['weather']}")

    status, trigger = ctx.post(
        "/api/route/trigger",
        {"kind": "rain", "position": list(KAZAN_START_POINT), "ttl_min": 60},
    )
    ensure(status == 200, f"trigger rain: HTTP {status}: {trigger}")
    ensure(trigger["kind"] == "rain", f"trigger kind={trigger['kind']}")
    ensure(
        trigger["overrides_active"].get("rain") is True,
        f"trigger overrides_active={trigger['overrides_active']}",
    )
    ensure(float(trigger["expires_at"]) > time.time(), "expires_at в прошлом")
    ensure("route" not in trigger, "trigger не должен возвращать route")
    ensure("replan_triggered" not in trigger, "trigger не должен запускать реплан")

    after_payload = copy.deepcopy(ctx.profiles["rainy_family"])
    after_payload.pop("weather_override", None)
    status, after = ctx.post("/api/route/optimize", after_payload)
    ensure(status == 200, f"optimize после rain trigger: HTTP {status}: {after}")
    ensure(after["weather"] == "rain", f"после триггера weather={after['weather']}")
    ensure(
        after["overrides_active"].get("rain") is True,
        f"overrides_active={after['overrides_active']}",
    )
    ensure(after["replan_triggered"] is False, "optimize не должен сам запускать реплан")

    def open_stats(body: Dict[str, Any]) -> Tuple[float, float]:
        points = body["route"]
        open_points = [
            point
            for point in points
            if ctx.attractions[int(point["attraction_id"])].indoor == 1
        ]
        share = len(open_points) / len(points) if points else 0.0
        return share, sum(float(p["S_effective"]) for p in open_points)

    before_share, before_open_s = open_stats(before)
    after_share, after_open_s = open_stats(after)
    ensure(
        after_share <= before_share + 1e-9,
        f"доля открытых объектов выросла при дожде: {before_share:.3f} -> {after_share:.3f}",
    )
    ensure(
        after_open_s <= before_open_s + 1e-9,
        f"суммарная S открытых выросла при дожде: {before_open_s:.4f} -> {after_open_s:.4f}",
    )
    return (
        f"weather rain, override активен; открытые: доля {before_share:.2f}->{after_share:.2f}, "
        f"S {before_open_s:.3f}->{after_open_s:.3f}; авто-реплана нет"
    )


def check_11_traffic_trigger(ctx: CheckContext) -> str:
    """11. trigger traffic/late: пробка влияет на время; traffic_enabled=false игнорирует."""
    reset_overrides(ctx)

    base = copy.deepcopy(ctx.profiles["balanced_tourist"])
    base["weather_override"] = "clear"
    base["traffic_enabled"] = True
    status, baseline = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"baseline optimize: HTTP {status}: {baseline}")
    ensure(baseline["traffic_applied"] is True, "baseline: traffic_applied != true")

    status, trigger = ctx.post(
        "/api/route/trigger",
        {
            "kind": "traffic",
            "position": list(KAZAN_START_POINT),
            "factor": 2.0,
            "ttl_min": 60,
        },
    )
    ensure(status == 200, f"trigger traffic: HTTP {status}: {trigger}")
    ensure(trigger["kind"] == "traffic", f"trigger kind={trigger['kind']}")
    ensure(
        approx_equal(trigger["overrides_active"].get("traffic_factor", 0.0), 2.0, 1e-9),
        f"trigger overrides_active={trigger['overrides_active']}",
    )
    ensure(float(trigger["expires_at"]) > time.time(), "expires_at в прошлом")
    ensure("route" not in trigger, "trigger не должен возвращать route")

    status, after = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"optimize после traffic trigger: HTTP {status}: {after}")
    ensure(
        approx_equal(after["overrides_active"].get("traffic_factor", 0.0), 2.0, 1e-9),
        f"after overrides_active={after['overrides_active']}",
    )
    ensure(
        after["total_time_min"] >= baseline["total_time_min"] - 1e-9,
        f"пробка ускорила маршрут: {baseline['total_time_min']:.3f} -> "
        f"{after['total_time_min']:.3f}",
    )

    # Повторный триггер в той же точке перезаписывает фактор и TTL.
    status, trigger2 = ctx.post(
        "/api/route/trigger",
        {
            "kind": "traffic",
            "position": list(KAZAN_START_POINT),
            "factor": 3.5,
            "ttl_min": 30,
        },
    )
    ensure(status == 200, f"trigger traffic 3.5: HTTP {status}: {trigger2}")
    ensure(
        approx_equal(trigger2["overrides_active"].get("traffic_factor", 0.0), 3.5, 1e-9),
        f"trigger2 overrides_active={trigger2['overrides_active']}",
    )
    status, after2 = ctx.post("/api/route/optimize", base)
    ensure(status == 200, f"optimize после factor=3.5: HTTP {status}: {after2}")
    ensure(
        approx_equal(after2["overrides_active"].get("traffic_factor", 0.0), 3.5, 1e-9),
        f"after2 overrides_active={after2['overrides_active']}",
    )
    ensure(
        after2["total_time_min"] > baseline["total_time_min"] + 1e-9,
        f"factor=3.5 не увеличил время: {baseline['total_time_min']:.3f} -> "
        f"{after2['total_time_min']:.3f}",
    )

    # late-триггер только логирует и не меняет overrides / не перестраивает.
    status, snapshot_before = ctx.get("/api/route/overrides")
    ensure(status == 200, f"GET /overrides: HTTP {status}: {snapshot_before}")
    status, late = ctx.post(
        "/api/route/trigger",
        {
            "kind": "late",
            "position": list(KAZAN_START_POINT),
            "ttl_min": 30,
            "session_id": "test-api",
        },
    )
    ensure(status == 200, f"trigger late: HTTP {status}: {late}")
    ensure(late["kind"] == "late", f"trigger late kind={late['kind']}")
    ensure(
        approx_equal(late["overrides_active"].get("traffic_factor", 0.0), 3.5, 1e-9),
        f"late overrides_active={late['overrides_active']}",
    )
    ensure(late["overrides_active"].get("rain") is False, f"late overrides_active={late['overrides_active']}")
    status, snapshot_after = ctx.get("/api/route/overrides")
    ensure(status == 200, f"GET /overrides: HTTP {status}: {snapshot_after}")
    ensure(snapshot_after == snapshot_before, "late-триггер изменил снимок overrides")

    # traffic_enabled=false: активный override игнорируется, флаг в meta.
    disabled_payload = copy.deepcopy(base)
    disabled_payload["traffic_enabled"] = False
    status, disabled = ctx.post("/api/route/optimize", disabled_payload)
    ensure(status == 200, f"traffic_enabled=false + override: HTTP {status}: {disabled}")
    ensure(disabled["traffic_applied"] is False, "traffic_enabled=false: traffic_applied != false")
    ensure(disabled["meta"].get("traffic_enabled") is False, "meta.traffic_enabled != false")
    ensure(
        disabled["meta"].get("traffic_override_disabled") is True,
        f"meta.traffic_override_disabled={disabled['meta'].get('traffic_override_disabled')}",
    )
    ensure(
        approx_equal(disabled["overrides_active"].get("traffic_factor", 0.0), 3.5, 1e-9),
        f"disabled overrides_active={disabled['overrides_active']}",
    )
    for point in disabled["route"]:
        ensure(
            abs(point["leg_duration_effective_min"] - point["leg_duration_min"]) <= 1e-9,
            f"traffic_enabled=false: override повлиял на плечо {point['attraction_id']}",
        )
    expected_total = sum(
        point["leg_duration_min"] + point["visit_duration_min"]
        for point in disabled["route"]
    )
    ensure(
        abs(disabled["total_time_min"] - expected_total) <= 1e-5,
        f"traffic_enabled=false: total_time={disabled['total_time_min']}, "
        f"сумма базовых={expected_total}",
    )
    return (
        f"время {baseline['total_time_min']:.1f} -> {after['total_time_min']:.1f} (x2.0) -> "
        f"{after2['total_time_min']:.1f} (x3.5); late без изменений; "
        f"traffic_enabled=false игнорирует override"
    )


def check_12_overrides_snapshot(ctx: CheckContext) -> str:
    """12. GET /api/route/overrides: совместный снимок rain/traffic и истечение TTL."""
    reset_overrides(ctx)
    lat_r = round(KAZAN_START_POINT[0], 3)
    lon_r = round(KAZAN_START_POINT[1], 3)

    status, _ = ctx.post(
        "/api/route/trigger",
        {"kind": "rain", "position": list(KAZAN_START_POINT), "ttl_min": 60},
    )
    ensure(status == 200, f"trigger rain: HTTP {status}")
    status, _ = ctx.post(
        "/api/route/trigger",
        {
            "kind": "traffic",
            "position": list(KAZAN_START_POINT),
            "factor": 2.5,
            "ttl_min": 60,
        },
    )
    ensure(status == 200, f"trigger traffic: HTTP {status}")

    status, snapshot = ctx.get("/api/route/overrides")
    ensure(status == 200, f"GET /overrides: HTTP {status}: {snapshot}")
    ensure("rain_points" in snapshot and "traffic_points" in snapshot, f"snapshot={snapshot}")
    ensure(
        any(
            approx_equal(point[0], lat_r, 1e-9) and approx_equal(point[1], lon_r, 1e-9)
            for point in snapshot["rain_points"]
        ),
        f"в rain_points нет Казани: {snapshot['rain_points']}",
    )
    ensure(
        any(
            approx_equal(point[0], lat_r, 1e-9)
            and approx_equal(point[1], lon_r, 1e-9)
            and approx_equal(point[2], 2.5, 1e-9)
            for point in snapshot["traffic_points"]
        ),
        f"в traffic_points нет Казани с factor=2.5: {snapshot['traffic_points']}",
    )

    # Точка с TTL=0 не должна попасть в снимок после sweep.
    other = [55.81, 49.20]
    other_lat = round(other[0], 3)
    other_lon = round(other[1], 3)
    status, _ = ctx.post(
        "/api/route/trigger",
        {"kind": "rain", "position": other, "ttl_min": 0},
    )
    ensure(status == 200, f"trigger rain ttl=0: HTTP {status}")
    status, _ = ctx.post(
        "/api/route/trigger",
        {"kind": "traffic", "position": other, "factor": 2.0, "ttl_min": 0},
    )
    ensure(status == 200, f"trigger traffic ttl=0: HTTP {status}")

    status, snapshot2 = ctx.get("/api/route/overrides")
    ensure(status == 200, f"GET /overrides: HTTP {status}: {snapshot2}")
    ensure(
        not any(
            approx_equal(point[0], other_lat, 1e-9)
            and approx_equal(point[1], other_lon, 1e-9)
            for point in snapshot2["rain_points"]
        ),
        f"истёкший rain остался в снимке: {snapshot2['rain_points']}",
    )
    ensure(
        not any(
            approx_equal(point[0], other_lat, 1e-9)
            and approx_equal(point[1], other_lon, 1e-9)
            for point in snapshot2["traffic_points"]
        ),
        f"истёкший traffic остался в снимке: {snapshot2['traffic_points']}",
    )
    ensure(
        any(
            approx_equal(point[0], lat_r, 1e-9) and approx_equal(point[1], lon_r, 1e-9)
            for point in snapshot2["rain_points"]
        ),
        "активный rain в Казани пропал после sweep",
    )
    reset_overrides(ctx)
    return (
        f"rain и traffic одновременно в снимке ({lat_r}, {lon_r}); "
        "истёкшие TTL=0 точки удалены"
    )


def check_13_unit_overrides(ctx: CheckContext) -> str:
    """13. Юнит-проверка TrafficOverrides без Flask и HTTP: TTL, округление, снимок."""
    # Импортируется только core.traffic (стандартная библиотека, без Flask).
    from core.traffic import TrafficOverrides

    store = TrafficOverrides(default_ttl_min=10)
    store.set_rain(55.7963, 49.1088, ttl_min=10)
    store.set_traffic(55.7963, 49.1088, 2.5, ttl_min=10)
    ensure(store.get_rain(55.7963, 49.1088) is True, "rain не найден")
    ensure(store.get_traffic(55.7963, 49.1088) == 2.5, "traffic factor не 2.5")

    snapshot = store.snapshot()
    expected = {
        "rain_points": [[55.796, 49.109]],
        "traffic_points": [[55.796, 49.109, 2.5]],
    }
    ensure(snapshot == expected, f"snapshot={snapshot}, ожидалось {expected}")

    # Координаты округляются до 3 знаков: та же точка в пределах ~100 м.
    ensure(store.get_rain(55.7961, 49.1091) is True, "округление rain не работает")
    ensure(store.get_traffic(55.7961, 49.1091) == 2.5, "округление traffic не работает")

    # TTL=0 истекает сразу и удаляется sweep().
    store.set_rain(56.0, 49.0, ttl_min=0)
    ensure(store.get_rain(56.0, 49.0) is False, "rain с TTL=0 не истёк")
    store.set_traffic(56.0, 49.0, 3.0, ttl_min=0)
    ensure(store.get_traffic(56.0, 49.0) is None, "traffic с TTL=0 не истёк")
    ensure(
        store.snapshot() == expected,
        f"истёкшие записи остались в snapshot={store.snapshot()}",
    )

    # Повторная установка перезаписывает factor, не плодя дубль.
    store.set_traffic(55.7963, 49.1088, 4.0, ttl_min=10)
    ensure(store.get_traffic(55.7963, 49.1088) == 4.0, "factor не перезаписался")
    ensure(
        store.snapshot()["traffic_points"] == [[55.796, 49.109, 4.0]],
        f"traffic_points={store.snapshot()['traffic_points']}",
    )

    # clear() очищает всё.
    store.clear()
    ensure(
        store.snapshot() == {"rain_points": [], "traffic_points": []},
        "clear() не очистил хранилище",
    )
    return "TTL=0/sweep/snapshot/coexistence/округление/перезапись/clear OK"


def check_14_swagger_docs(ctx: CheckContext) -> str:
    """14. /api/docs (HTML 200) и /api/openapi.json (пути, методы, схемы)."""
    docs_status, docs_type, docs_text = ctx.api.get_raw("/api/docs")
    ensure(
        docs_status == 200,
        f"/api/docs: HTTP {docs_status}: {docs_text[:200]}",
    )
    ensure(
        "text/html" in docs_type.lower(),
        f"/api/docs Content-Type={docs_type!r}, ожидался text/html",
    )
    ensure("<html" in docs_text.lower(), "/api/docs: ответ не похож на HTML")

    spec_status, spec_type, spec_text = ctx.api.get_raw("/api/openapi.json")
    ensure(
        spec_status == 200,
        f"/api/openapi.json: HTTP {spec_status}: {spec_text[:200]}",
    )
    ensure(
        "application/json" in spec_type.lower(),
        f"/api/openapi.json Content-Type={spec_type!r}",
    )
    try:
        spec = json.loads(spec_text)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"/api/openapi.json: невалидный JSON: {exc}") from exc
    ensure(isinstance(spec, dict), "/api/openapi.json: ожидался JSON-объект")

    info = spec.get("info") or {}
    ensure(
        info.get("title") == "Volga Trip Planner API",
        f"info.title={info.get('title')!r}",
    )
    ensure(str(info.get("version")) == "1.0.0", f"info.version={info.get('version')!r}")
    ensure(
        bool(str(info.get("description") or "").strip()),
        "info.description пустой",
    )
    ensure(
        str(spec.get("openapi") or "").startswith("3."),
        f"openapi={spec.get('openapi')!r}",
    )

    paths = spec.get("paths") or {}
    ensure(isinstance(paths, dict), "paths не объект")
    for method, path in NEW_ROUTE_ENDPOINTS:
        ensure(path in paths, f"в spec нет пути {path}")
        item = paths[path]
        ensure(method in item, f"в spec нет {method.upper()} {path}")
        operation = item[method]
        ensure(
            isinstance(operation.get("tags"), list) and operation["tags"],
            f"{method.upper()} {path}: нет тега",
        )
        summary = operation.get("summary")
        ensure(
            isinstance(summary, str) and summary.strip(),
            f"{method.upper()} {path}: нет summary",
        )
        description = operation.get("description")
        ensure(
            isinstance(description, str) and description.strip(),
            f"{method.upper()} {path}: нет description",
        )
        responses = operation.get("responses") or {}
        ensure("200" in responses, f"{method.upper()} {path}: нет ответа 200")
        if method == "post":
            ensure(
                isinstance(operation.get("requestBody"), dict),
                f"POST {path}: нет requestBody",
            )

    missing_legacy = [path for path in LEGACY_ENDPOINT_PATHS if path not in paths]
    ensure(not missing_legacy, f"в spec нет старых путей: {missing_legacy}")
    ensure(
        len(paths) >= len(NEW_ROUTE_ENDPOINTS) + len(LEGACY_ENDPOINT_PATHS),
        f"в spec только {len(paths)} путей",
    )

    schemas = (spec.get("components") or {}).get("schemas") or {}
    ensure(isinstance(schemas, dict), "components.schemas не объект")
    missing_schemas = [
        name for name in REQUIRED_OPENAPI_SCHEMAS if name not in schemas
    ]
    ensure(
        not missing_schemas,
        f"в components.schemas нет моделей: {missing_schemas}",
    )
    return (
        f"/api/docs 200 text/html; openapi.json: {len(paths)} путей "
        f"(7 новых + {len(LEGACY_ENDPOINT_PATHS)} старых), "
        f"{len(schemas)} схем"
    )


def check_15_openapi_validation(ctx: CheckContext) -> str:
    """15. Валидация OpenAPI через openapi-spec-validator (warning если нет)."""
    status, spec = ctx.get("/api/openapi.json")
    ensure(status == 200, f"/api/openapi.json: HTTP {status}: {spec}")
    ensure(isinstance(spec, dict) and spec, "/api/openapi.json: пустой ответ")

    try:
        from openapi_spec_validator import validate
    except ImportError:
        warning = (
            "WARNING: пакет openapi-spec-validator не установлен — "
            "валидация OpenAPI пропущена"
        )
        print(warning)
        return "WARNING: openapi-spec-validator не установлен, проверка пропущена"

    try:
        validate(spec)
    except Exception as exc:  # noqa: BLE001 - показываем причину невалидности
        raise AssertionError(
            f"OpenAPI не прошёл валидацию: {type(exc).__name__}: {exc}"
        ) from exc
    return "OpenAPI 3.0.3 прошёл openapi-spec-validator"


def check_16_docs_guard(ctx: CheckContext) -> str:
    """16. /api/docs закрыт при APP_ROLE=tourist и API_DOCS_ENABLED=false."""
    import config

    if ctx.services is None:
        status, ctype, _ = ctx.api.get_raw("/api/docs")
        ensure(
            status == 200 and "text/html" in ctype.lower(),
            f"remote /api/docs: HTTP {status}, Content-Type={ctype!r}",
        )
        return "remote: /api/docs 200; APP_ROLE/API_DOCS_ENABLED проверяются только в in-process"

    previous_role = getattr(config, "APP_ROLE", "researcher")
    previous_enabled = getattr(config, "API_DOCS_ENABLED", True)
    notes: List[str] = []
    try:
        config.APP_ROLE = "tourist"
        role_status, _, role_text = ctx.api.get_raw("/api/docs")
        ensure(
            role_status in (403, 404),
            f"APP_ROLE=tourist: /api/docs HTTP {role_status}: {role_text[:200]}",
        )
        json_status, _ = ctx.get("/api/openapi.json")
        ensure(
            json_status == 200,
            f"APP_ROLE=tourist: /api/openapi.json HTTP {json_status}",
        )
        notes.append(f"APP_ROLE=tourist -> /api/docs {role_status}, JSON 200")

        config.APP_ROLE = previous_role
        config.API_DOCS_ENABLED = False
        enabled_status, _, enabled_text = ctx.api.get_raw("/api/docs")
        ensure(
            enabled_status in (403, 404),
            f"API_DOCS_ENABLED=false: /api/docs HTTP {enabled_status}: {enabled_text[:200]}",
        )
        json_status2, _ = ctx.get("/api/openapi.json")
        ensure(
            json_status2 == 200,
            f"API_DOCS_ENABLED=false: /api/openapi.json HTTP {json_status2}",
        )
        notes.append(f"API_DOCS_ENABLED=false -> /api/docs {enabled_status}, JSON 200")
    finally:
        config.APP_ROLE = previous_role
        config.API_DOCS_ENABLED = previous_enabled

    restored_status, restored_type, _ = ctx.api.get_raw("/api/docs")
    ensure(
        restored_status == 200 and "text/html" in restored_type.lower(),
        f"после восстановления настроек /api/docs: HTTP {restored_status}",
    )
    notes.append("после восстановления /api/docs снова 200")
    return "; ".join(notes)


CHECKS: List[Tuple[int, str, Callable[[CheckContext], str]]] = [
    (1, "optimize: 5 профилей и поля RouteResponse", check_01_profiles),
    (2, "algorithms, валидация 400/422 и крайние случаи", check_02_algorithms_and_validation),
    (3, "force_rain: сравнение clear/rain (K_weather)", check_03_force_rain),
    (4, "traffic: утро > обед, traffic_enabled=false", check_04_traffic),
    (5, "replan: без visited, старт из current_position", check_05_replan),
    (6, "lab/experiment: прогоны, summary, роль", check_06_lab_experiment),
    (7, "mark-visited: +5 мин без перестроения", check_07_mark_within_threshold),
    (8, "mark-visited: +25 мин -> time_deviation", check_08_mark_late_replan),
    (9, "mark-visited: replan_if_late=false, рано, no_plan, 400", check_09_mark_other_cases),
    (10, "trigger rain: погода rain, override, без реплана", check_10_rain_trigger),
    (11, "trigger traffic/late + traffic_enabled=false", check_11_traffic_trigger),
    (12, "overrides: снимок rain/traffic и TTL=0", check_12_overrides_snapshot),
    (13, "unit TrafficOverrides без Flask", check_13_unit_overrides),
    (14, "swagger: /api/docs и /api/openapi.json (пути, схемы)", check_14_swagger_docs),
    (15, "swagger: валидация OpenAPI (openapi-spec-validator)", check_15_openapi_validation),
    (16, "swagger: закрытие docs при tourist / API_DOCS_ENABLED=false", check_16_docs_guard),
]


def _print_table(results: List[Tuple[int, str, str, float, str]]) -> None:
    print("\n=== Итоговая таблица проверок ===")
    header = f"{'№':>3} | {'Проверка':<54} | {'Статус':<6} | {'Время':>7} | Детали"
    print(header)
    print("-" * len(header))
    for number, title, status, elapsed, details in results:
        short_title = title if len(title) <= 54 else title[:51] + "..."
        print(
            f"{number:>3} | {short_title:<54} | {status:<6} | "
            f"{elapsed:>6.2f}с | {details}"
        )
    print("-" * len(header))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Проверка HTTP API этапа C и Swagger/OpenAPI (16 проверок, PASS/FAIL таблица)."
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="URL запущенного сервера (например http://127.0.0.1:5000); "
        "по умолчанию используется Flask test client.",
    )
    args = parser.parse_args(argv)

    try:
        import config
        from core.data import load_attractions

        attractions_list = load_attractions(config.ATTRACTIONS_CSV)
        attractions = {int(a.id): a for a in attractions_list}
    except Exception as exc:  # noqa: BLE001 - внятная диагностика запуска
        print(f"Не удалось загрузить данные для проверок: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return 1

    services: Any = None
    if args.base_url:
        api = ApiClient(base_url=args.base_url)
        print(f"Режим: HTTP-клиент, base_url={api.base_url}")
    else:
        try:
            from app import create_app

            app = create_app()
            services = app.extensions["services"]

            def _fake_clear(lat: float, lon: float) -> Dict[str, Any]:
                # Детерминированная «ясная» погода без выхода в интернет.
                return {
                    "hourly": {
                        "time": [],
                        "precipitation_probability": [0],
                    }
                }

            services.weather._fetch_open_meteo = _fake_clear
            services.overrides.clear()
            services.weather.clear_cache()
            api = ApiClient(flask_client=app.test_client(), services=services)
            print("Режим: Flask test client (отдельный сервер не нужен)")
        except Exception as exc:  # noqa: BLE001
            print(f"Не удалось создать Flask-приложение: {type(exc).__name__}: {exc}")
            traceback.print_exc()
            return 1

    ctx = CheckContext(api, services, build_profiles(), attractions)
    results: List[Tuple[int, str, str, float, str]] = []
    try:
        for number, title, function in CHECKS:
            started = time.perf_counter()
            try:
                details = function(ctx)
                status = "PASS"
                message = str(details or "")
            except Exception as exc:  # noqa: BLE001 - отчёт о падении проверки
                status = "FAIL"
                message = f"{type(exc).__name__}: {exc}"
                print(f"\n[{status}] Проверка {number}: {title}")
                traceback.print_exc()
            elapsed = time.perf_counter() - started
            results.append((number, title, status, elapsed, message))
            print(f"[{status}] {number:>2}. {title} — {message}")
    finally:
        try:
            reset_overrides(ctx)
        except Exception:  # noqa: BLE001 - очистка не должна маскировать результат
            pass

    _print_table(results)
    passed = sum(1 for item in results if item[2] == "PASS")
    failed = len(results) - passed
    print(f"\nИтого: {passed}/{len(results)} проверок пройдено, FAIL: {failed}.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
