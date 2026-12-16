"""OpenAPI 3 schema components for the Volga Trip Planner API.

All request/response models from ``api/schemas.py`` (plain dataclasses) and the
legacy CSV-backed entities are described once here and referenced from the
path definitions via ``$ref: "#/components/schemas/<Name>"``.
"""

from __future__ import annotations

from typing import Any, Dict, List

from api.openapi_route import OPTIMIZE_REQUEST_EXAMPLE


_EXTRA_KEY_MAP = {
    "minimum": "minimum",
    "maximum": "maximum",
    "exclusive_minimum": "exclusiveMinimum",
    "min_items": "minItems",
    "max_items": "maxItems",
    "additional_properties": "additionalProperties",
}


def _camel_extra(extra: Dict[str, Any]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in extra.items():
        if key == "exclusive_minimum":
            result["minimum"] = value
            result["exclusiveMinimum"] = True
        else:
            result[_EXTRA_KEY_MAP.get(key, key)] = value
    return result


def _prop(type_: str, description: str, example: Any = None, **extra: Any) -> Dict[str, Any]:
    result: Dict[str, Any] = {"type": type_, "description": description}
    if example is not None:
        result["example"] = example
    result.update(_camel_extra(extra))
    return result


def _ref(name: str, description: str = "", nullable: bool = False) -> Dict[str, Any]:
    if not description and not nullable:
        return {"$ref": f"#/components/schemas/{name}"}
    result: Dict[str, Any] = {"allOf": [{"$ref": f"#/components/schemas/{name}"}]}
    if description:
        result["description"] = description
    if nullable:
        result["nullable"] = True
    return result


def _array(
    items: Any,
    description: str,
    example: Any = None,
    **extra: Any,
) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "type": "array",
        "items": items,
        "description": description,
    }
    if example is not None:
        result["example"] = example
    result.update(_camel_extra(extra))
    return result


def _object(
    properties: Dict[str, Any],
    description: str,
    required: List[str] = None,
    example: Any = None,
    **extra: Any,
) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "type": "object",
        "description": description,
        "properties": properties,
    }
    if required:
        result["required"] = list(required)
    if example is not None:
        result["example"] = example
    result.update(_camel_extra(extra))
    return result

REPLAN_EXAMPLE: Dict[str, Any] = {
    **OPTIMIZE_REQUEST_EXAMPLE,
    "current_position": [55.799444, 49.104167],
    "visited_ids": [124, 131],
    "replan_reason": "manual",
}

ROUTE_POINT_EXAMPLE: Dict[str, Any] = {
    "attraction_id": 124,
    "name": "Казанский Кремль",
    "arrival_time": 540,
    "arrival_clock": "09:00",
    "visit_duration_min": 90.0,
    "cost_rub": 300.0,
    "leg_distance_km": 0.0,
    "leg_duration_min": 0.0,
    "leg_duration_effective_min": 0.0,
    "S_effective": 2.4,
    "category": "fortresses",
    "region": "tatarstan",
}

ROUTE_RESPONSE_EXAMPLE: Dict[str, Any] = {
    "route": [ROUTE_POINT_EXAMPLE],
    "n_visited": 1,
    "total_utility": 2.4,
    "total_time_min": 90.0,
    "total_time_limit_min": 480,
    "total_cost_rub": 300.0,
    "total_budget_rub": 5000.0,
    "total_distance_km": 0.0,
    "feasible": True,
    "violations": [],
    "fitness": 2.4,
    "algorithm": "greedy",
    "elapsed_sec": 0.02,
    "iterations": 1,
    "history": [],
    "weather": "clear",
    "traffic_applied": False,
    "replan_triggered": False,
    "replan_reason": None,
    "overrides_active": {"rain": False, "traffic_factor": None},
    "meta": {
        "algorithm": "greedy",
        "elapsed_sec": 0.02,
        "iterations": 1,
        "traffic_enabled": True,
        "traffic_multiplier": 1.0,
        "weather": "clear",
    },
}

ATTRACTION_EXAMPLE: Dict[str, Any] = {
    "id": "124",
    "name": "Казанский Кремль",
    "description": "Историко-архитектурный комплекс в центре Казани.",
    "coordinates": "55.798889, 49.105556",
    "photo": "kazan_kremlin.jpg",
    "video": "https://youtu.be/PUc856NntXc",
    "audio_guide": "Казанский Кремль — объект Всемирного наследия ЮНЕСКО.",
    "visit_mode": "пеший",
    "working_hours": "08:00-22:00",
    "contacts": "+7 (843) 567-80-00",
    "price": "free",
    "price_text": "Бесплатно",
    "era": "XVI век",
    "region": "tatarstan",
    "category": "fortresses",
}

NEARBY_ATTRACTION_EXAMPLE: Dict[str, Any] = {**ATTRACTION_EXAMPLE, "distance": 0.0}


def build_schemas() -> Dict[str, Dict[str, Any]]:
    """Return all ``components/schemas`` definitions."""
    schemas: Dict[str, Dict[str, Any]] = {
        # ------------------------------------------------------------------
        # Shared error model
        # ------------------------------------------------------------------
        "ErrorResponse": _object(
            {
                "error": _prop("string", "Текст ошибки.", "Field 'budget' must be >= 0"),
                "details": {
                    "description": "Дополнительные детали ошибки (объект, строка или список).",
                },
                "available": _array(
                    {"type": "string"},
                    "Список доступных алгоритмов (для ответа 422).",
                    ["greedy", "random_search"],
                ),
                "available_algorithms": _array(
                    {"type": "string"},
                    "Дублирующий список доступных алгоритмов (для ответа 422).",
                    ["greedy", "random_search"],
                ),
            },
            "Единый формат тела ошибки: {\"error\": \"...\", \"details\": ...}. "
            "Для 422 дополнительно передаются available и available_algorithms.",
            required=["error"],
            example={"error": "Field 'budget' must be >= 0"},
        ),
        # ------------------------------------------------------------------
        # Stage C route optimisation requests
        # ------------------------------------------------------------------
        "RouteRequest": _object(
            {
                "region": _prop(
                    "string",
                    "Необязательный фильтр по региону (код региона).",
                    "tatarstan",
                    nullable=True,
                ),
                "budget": _prop(
                    "number",
                    "Бюджет поездки в рублях, должен быть >= 0.",
                    5000,
                    minimum=0,
                ),
                "time_limit": _prop(
                    "integer",
                    "Лимит времени в минутах, должен быть > 0.",
                    480,
                ),
                "transport": _prop(
                    "string",
                    "Транспорт: car или foot.",
                    "car",
                    enum=["car", "foot"],
                    default="car",
                ),
                "preferences": _prop(
                    "object",
                    "Веса интересов пользователя: ключ — категория, значение — вес.",
                    {"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
                    additionalProperties={"type": "number"},
                ),
                "mode": _prop(
                    "string",
                    "Режим оптимизации: balanced, budget или express.",
                    "balanced",
                    enum=["balanced", "budget", "express"],
                    default="balanced",
                ),
                "algorithm": _prop(
                    "string",
                    "Имя алгоритма из /api/route/algorithms (по умолчанию greedy).",
                    "greedy",
                    default="greedy",
                ),
                "start_point": {**_ref("RouteStartPoint", nullable=True)},
                "start_time": _prop(
                    "integer",
                    "Время старта в минутах от полуночи (540 = 09:00).",
                    540,
                    minimum=0,
                    default=540,
                ),
                "start_weekday": _prop(
                    "integer",
                    "День недели старта: 0=Пн ... 6=Вс.",
                    0,
                    minimum=0,
                    maximum=6,
                    default=0,
                ),
                "with_children": _prop(
                    "boolean",
                    "Учитывать семейные ограничения (с детьми).",
                    False,
                    default=False,
                ),
                "accessibility_min": _prop(
                    "integer",
                    "Минимальный уровень доступности объекта (>= 0).",
                    0,
                    minimum=0,
                    default=0,
                ),
                "current_season": _prop(
                    "string",
                    "Сезон: s (лето), sp (весна), au (осень), w (зима).",
                    "s",
                    enum=["s", "sp", "au", "w"],
                    nullable=True,
                ),
                "weather_override": _prop(
                    "string",
                    "Ручной override погоды: clear, rain или unknown.",
                    "clear",
                    enum=["clear", "rain", "unknown"],
                    nullable=True,
                ),
                "force_rain": _prop(
                    "boolean",
                    "Принудительный дождь; требует start_point.",
                    False,
                    default=False,
                ),
                "rain_ttl_min": _prop(
                    "integer",
                    "TTL ручного дождя в минутах (>= 0).",
                    60,
                    minimum=0,
                    default=60,
                ),
                "force_traffic": _prop(
                    "boolean",
                    "Принудительная пробка; требует start_point.",
                    False,
                    default=False,
                ),
                "traffic_factor": _prop(
                    "number",
                    "Множитель пробки (> 0).",
                    2.0,
                    exclusive_minimum=0,
                    default=2.0,
                ),
                "traffic_ttl_min": _prop(
                    "integer",
                    "TTL ручной пробки в минутах (>= 0).",
                    60,
                    minimum=0,
                    default=60,
                ),
                "traffic_enabled": _prop(
                    "boolean",
                    "Учитывать ли пробки при расчёте.",
                    True,
                    default=True,
                ),
                "traffic_override": _prop(
                    "number",
                    "Ручной множитель пробки (> 0).",
                    None,
                    nullable=True,
                ),
                "seed": _prop(
                    "integer",
                    "Seed случайного поиска (для воспроизводимости).",
                    42,
                    default=42,
                ),
            },
            "Параметры профиля пользователя для optimize/replan/experiment. "
            "Обязательны только budget и time_limit; остальные поля имеют значения по умолчанию.",
            required=["budget", "time_limit"],
            example=OPTIMIZE_REQUEST_EXAMPLE,
        ),
        "RouteStartPoint": {
            "type": "array",
            "description": "Координаты старта [latitude, longitude].",
            "items": {"type": "number"},
            "minItems": 2,
            "maxItems": 2,
            "example": [55.7963, 49.1088],
        },
        "ReplanRequest": {
            "description": "RouteRequest плюс текущая позиция и список уже посещённых "
            "достопримечательностей. current_position обязателен; посещённые id "
            "исключаются из нового маршрута, а первое плечо считается от current_position.",
            "allOf": [
                {"$ref": "#/components/schemas/RouteRequest"},
                _object(
                    {
                        "current_position": {
                            **_ref("RouteStartPoint"),
                            "description": "Текущая позиция [latitude, longitude], "
                            "обязательное поле для replan.",
                        },
                        "visited_ids": _array(
                            {"type": "integer"},
                            "Идентификаторы уже посещённых достопримечательностей.",
                            [124, 131],
                        ),
                        "replan_reason": _prop(
                            "string",
                            "Причина перестроения (manual, time_deviation и т.п.).",
                            "manual",
                            nullable=True,
                        ),
                    },
                    "Дополнительные поля replan-запроса.",
                    required=["current_position"],
                ),
            ],
            "required": ["budget", "time_limit", "current_position"],
            "example": REPLAN_EXAMPLE,
        },
        "MarkVisitedRequest": _object(
            {
                "attraction_id": _prop(
                    "integer",
                    "Идентификатор посещённой достопримечательности (должен существовать).",
                    124,
                ),
                "actual_arrival_time_min": _prop(
                    "integer",
                    "Фактическое время прибытия в минутах от полуночи.",
                    45,
                    minimum=0,
                ),
                "current_position": {
                    **_ref("RouteStartPoint", nullable=True),
                    "description": "Текущая позиция [latitude, longitude] для возможного replan.",
                },
                "session_id": _prop("string", "Необязательный идентификатор сессии.", None, nullable=True),
                "replan_if_late": _prop(
                    "boolean",
                    "Перестраивать ли маршрут при опоздании.",
                    True,
                    default=True,
                ),
                "base_request": _ref(
                    "RouteRequest",
                    "Исходный профиль для автоматического replan при опоздании.",
                    nullable=True,
                ),
                "visited_ids": _array(
                    {"type": "integer"},
                    "Дополнительные посещённые id.",
                    [],
                ),
            },
            "Отметка о посещении объекта и фактическом времени прибытия.",
            required=["attraction_id", "actual_arrival_time_min"],
            example={
                "attraction_id": 124,
                "actual_arrival_time_min": 45,
                "current_position": [55.799444, 49.104167],
                "replan_if_late": True,
                "base_request": OPTIMIZE_REQUEST_EXAMPLE,
            },
        ),
        "TriggerRequest": _object(
            {
                "kind": _prop(
                    "string",
                    "Тип триггера: rain, traffic или late.",
                    "rain",
                    enum=["rain", "traffic", "late"],
                ),
                "position": {
                    **_ref("RouteStartPoint"),
                    "description": "Координаты точки триггера [latitude, longitude].",
                },
                "factor": _prop(
                    "number",
                    "Множитель пробки для kind=traffic (> 0); по умолчанию 2.0.",
                    2.0,
                    exclusive_minimum=0,
                    default=2.0,
                ),
                "ttl_min": _prop(
                    "integer",
                    "Время жизни триггера в минутах (>= 0).",
                    60,
                    minimum=0,
                    default=60,
                ),
                "session_id": _prop("string", "Необязательный идентификатор сессии.", None, nullable=True),
            },
            "Ручной временный триггер дождя, пробки или опоздания.",
            required=["kind", "position"],
            example={
                "kind": "rain",
                "position": [55.7963, 49.1088],
                "factor": 2.0,
                "ttl_min": 60,
            },
        ),
        # ------------------------------------------------------------------
        # Stage C route optimisation responses
        # ------------------------------------------------------------------
        "RoutePoint": _object(
            {
                "attraction_id": _prop("integer", "Идентификатор достопримечательности.", 124),
                "name": _prop("string", "Название достопримечательности.", "Казанский Кремль"),
                "arrival_time": _prop("integer", "Время прибытия в минутах от полуночи.", 540),
                "arrival_clock": _prop("string", "Время прибытия в формате HH:MM.", "09:00"),
                "visit_duration_min": _prop("number", "Длительность визита в минутах.", 90.0),
                "cost_rub": _prop("number", "Стоимость посещения в рублях.", 300.0),
                "leg_distance_km": _prop("number", "Расстояние от предыдущей точки, км.", 0.0),
                "leg_duration_min": _prop("number", "Базовое время в пути, мин.", 0.0),
                "leg_duration_effective_min": _prop(
                    "number", "Время в пути с учётом пробок, мин.", 0.0
                ),
                "S_effective": _prop("number", "Эффективная полезность точки.", 2.4),
                "category": _prop("string", "Категория объекта.", "fortresses"),
                "region": _prop("string", "Код региона.", "tatarstan"),
            },
            "Одна точка построенного маршрута.",
            required=[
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
            ],
            example=ROUTE_POINT_EXAMPLE,
        ),
        "OverridesState": _object(
            {
                "rain": _prop("boolean", "Активен ли дождевой override в точке.", False),
                "traffic_factor": _prop(
                    "number",
                    "Множитель пробки в точке или null, если пробки нет.",
                    2.0,
                    nullable=True,
                ),
            },
            "Снимок активных ручных override'ов в текущей позиции.",
            required=["rain", "traffic_factor"],
            example={"rain": False, "traffic_factor": None},
        ),
        "RouteResponse": _object(
            {
                "route": _array(_ref("RoutePoint"), "Точки маршрута по порядку посещения.", [ROUTE_POINT_EXAMPLE]),
                "n_visited": _prop("integer", "Число посещённых объектов.", 1),
                "total_utility": _prop("number", "Суммарная полезность маршрута.", 2.4),
                "total_time_min": _prop("number", "Суммарное время маршрута, мин.", 90.0),
                "total_time_limit_min": _prop("integer", "Лимит времени запроса, мин.", 480),
                "total_cost_rub": _prop("number", "Суммарная стоимость, руб.", 300.0),
                "total_budget_rub": _prop("number", "Бюджет запроса, руб.", 5000.0),
                "total_distance_km": _prop("number", "Суммарная дистанция, км.", 0.0),
                "feasible": _prop("boolean", "Маршрут удовлетворяет всем ограничениям.", True),
                "violations": _array(
                    {"type": "string"},
                    "Список нарушенных ограничений (пуст при feasible=true).",
                    [],
                ),
                "fitness": _prop("number", "Значение целевой функции.", 2.4),
                "algorithm": _prop("string", "Использованный алгоритм.", "greedy"),
                "elapsed_sec": _prop("number", "Время работы алгоритма, сек.", 0.02),
                "iterations": _prop("integer", "Число итераций алгоритма.", 1),
                "history": _array({"type": "number"}, "История лучшего fitness по итерациям.", []),
                "weather": _prop(
                    "string", "Погода, учтённая при расчёте.", "clear", enum=["clear", "rain", "unknown"]
                ),
                "traffic_applied": _prop("boolean", "Применялись ли пробки.", False),
                "replan_triggered": _prop("boolean", "Был ли маршрут перестроен.", False),
                "replan_reason": _prop(
                    "string", "Причина перестроения или null.", None, nullable=True
                ),
                "overrides_active": _ref(
                    "OverridesState", "Активные ручные override'ы в позиции старта."
                ),
                "meta": _prop(
                    "object",
                    "Отладочные метаданные: algorithm, elapsed_sec, iterations, "
                    "traffic_enabled, traffic_multiplier, weather и др.",
                    ROUTE_RESPONSE_EXAMPLE["meta"],
                    additionalProperties=True,
                ),
            },
            "Результат построения или перестроения маршрута.",
            required=[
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
            ],
            example=ROUTE_RESPONSE_EXAMPLE,
        ),
        "MarkVisitedResponse": _object(
            {
                "visited_ids": _array(
                    {"type": "integer"}, "Накопленный список посещённых id.", [124]
                ),
                "deviation_min": _prop(
                    "integer",
                    "Отклонение факта от плана: actual - planned (может быть < 0).",
                    5,
                ),
                "replan_triggered": _prop("boolean", "Запущено ли перестроение.", False),
                "replan_reason": _prop(
                    "string",
                    "Причина перестроения (time_deviation, no_plan и т.п.) или null.",
                    None,
                    nullable=True,
                ),
                "route": _ref(
                    "RouteResponse",
                    "Новый маршрут, если перестроение было запущено; иначе null.",
                    nullable=True,
                ),
            },
            "Ответ mark-visited: решение об опоздании и, при необходимости, новый маршрут.",
            required=["visited_ids", "deviation_min", "replan_triggered"],
            example={
                "visited_ids": [124],
                "deviation_min": 5,
                "replan_triggered": False,
                "replan_reason": None,
                "route": None,
            },
        ),
        "TriggerResponse": _object(
            {
                "kind": _prop("string", "Тип применённого триггера.", "rain", enum=["rain", "traffic", "late"]),
                "expires_at": _prop(
                    "number", "Unix-время истечения триггера (секунды).", 1766000000.0
                ),
                "overrides_active": _ref("OverridesState", "Активные override'ы в точке триггера."),
            },
            "Ответ на ручной триггер: тип, срок действия и текущее состояние override'ов.",
            required=["kind", "expires_at", "overrides_active"],
            example={
                "kind": "rain",
                "expires_at": 1766000000.0,
                "overrides_active": {"rain": True, "traffic_factor": None},
            },
        ),
        "OverridesResponse": _object(
            {
                "rain_points": _array(
                    _array({"type": "number"}, "Координаты [lat, lon], округлённые до 3 знаков."),
                    "Активные точки дождя.",
                    [[55.796, 49.109]],
                ),
                "traffic_points": _array(
                    _array(
                        {"type": "number"},
                        "Координаты [lat, lon] и множитель пробки.",
                    ),
                    "Активные точки пробок.",
                    [[55.796, 49.109, 2.0]],
                ),
            },
            "Снимок активных ручных override'ов после удаления истёкших записей.",
            required=["rain_points", "traffic_points"],
            example={
                "rain_points": [[55.796, 49.109]],
                "traffic_points": [[55.796, 49.109, 2.0]],
            },
        ),
        "AlgorithmInfo": _object(
            {
                "name": _prop("string", "Имя алгоритма.", "greedy"),
                "description": _prop(
                    "string",
                    "Человекочитаемое описание алгоритма.",
                    "Жадный выбор: на каждом шаге берётся объект с максимальной полезностью...",
                ),
                "params": _prop(
                    "object",
                    "Описание параметров алгоритма (имя -> текст).",
                    {"seed": "seed для воспроизводимости поиска"},
                    additionalProperties={"type": "string"},
                ),
            },
            "Описание зарегистрированного алгоритма оптимизации.",
            required=["name", "description", "params"],
            example={
                "name": "greedy",
                "description": "Жадный выбор: на каждом шаге берётся объект с максимальной полезностью.",
                "params": {"seed": "seed для воспроизводимости поиска"},
            },
        ),
        "AlgorithmsResponse": _object(
            {
                "algorithms": _array(
                    _ref("AlgorithmInfo"), "Доступные алгоритмы.", []
                ),
                "available_seeds": _array(
                    {"type": "integer"},
                    "Рекомендуемые seed'ы (может быть пустым).",
                    [],
                ),
            },
            "Список алгоритмов оптимизации и их параметров.",
            required=["algorithms", "available_seeds"],
            example={
                "algorithms": [
                    {
                        "name": "greedy",
                        "description": "Жадный выбор: на каждом шаге берётся объект с максимальной полезностью.",
                        "params": {"seed": "seed для воспроизводимости поиска"},
                    },
                    {
                        "name": "random_search",
                        "description": "Случайный перебор (baseline): перебирает k случайных маршрутов.",
                        "params": {
                            "seed": "начальное зерно генерации случайных чисел",
                            "k": "число случайных попыток (по умолчанию 200)",
                        },
                    },
                ],
                "available_seeds": [],
            },
        ),
        # ------------------------------------------------------------------
        # Stage C lab experiment
        # ------------------------------------------------------------------
        "ExperimentRequest": _object(
            {
                "base": _ref("RouteRequest", "Базовый профиль запроса для всех прогонов."),
                "algorithms": _array(
                    {"type": "string"},
                    "Непустой список имён алгоритмов.",
                    ["greedy", "random_search"],
                    min_items=1,
                ),
                "runs": _prop(
                    "integer",
                    "Число прогонов на алгоритм (1..50), по умолчанию 10.",
                    3,
                    minimum=1,
                    maximum=50,
                    default=10,
                ),
                "seeds": _array(
                    {"type": "integer"},
                    "Необязательный явный список seed'ов (до 50).",
                    None,
                    nullable=True,
                ),
            },
            "Запрос batch-эксперимента: базовый профиль, алгоритмы и число прогонов.",
            required=["base", "algorithms"],
            example={
                "base": OPTIMIZE_REQUEST_EXAMPLE,
                "algorithms": ["greedy", "random_search"],
                "runs": 3,
            },
        ),
        "ExperimentResult": _object(
            {
                "algorithm": _prop("string", "Имя алгоритма.", "greedy"),
                "seed": _prop("integer", "Seed прогона.", 42),
                "fitness": _prop("number", "Fitness маршрута.", 2.4),
                "feasible": _prop("boolean", "Маршрут допустим.", True),
                "n_visited": _prop("integer", "Число посещённых объектов.", 4),
                "elapsed_sec": _prop("number", "Время прогона, сек.", 0.02),
                "iterations": _prop("integer", "Число итераций.", 1),
            },
            "Результат одного прогона алгоритма на одном seed.",
            required=[
                "algorithm",
                "seed",
                "fitness",
                "feasible",
                "n_visited",
                "elapsed_sec",
                "iterations",
            ],
            example={
                "algorithm": "greedy",
                "seed": 42,
                "fitness": 2.4,
                "feasible": True,
                "n_visited": 4,
                "elapsed_sec": 0.02,
                "iterations": 1,
            },
        ),
        "ExperimentSummary": _object(
            {
                "algorithm": _prop("string", "Имя алгоритма.", "greedy"),
                "mean_fitness": _prop("number", "Средний fitness.", 2.4),
                "std_fitness": _prop("number", "Стандартное отклонение fitness.", 0.05),
                "best_fitness": _prop("number", "Лучший fitness.", 2.45),
                "mean_n_visited": _prop("number", "Среднее число посещённых объектов.", 4.0),
                "mean_elapsed_sec": _prop("number", "Среднее время прогона, сек.", 0.02),
                "feasibility_rate": _prop("number", "Доля допустимых маршрутов (0..1).", 1.0),
            },
            "Агрегированные метрики по алгоритму.",
            required=[
                "algorithm",
                "mean_fitness",
                "std_fitness",
                "best_fitness",
                "mean_n_visited",
                "mean_elapsed_sec",
                "feasibility_rate",
            ],
            example={
                "algorithm": "greedy",
                "mean_fitness": 2.4,
                "std_fitness": 0.05,
                "best_fitness": 2.45,
                "mean_n_visited": 4.0,
                "mean_elapsed_sec": 0.02,
                "feasibility_rate": 1.0,
            },
        ),
        "ExperimentResponse": _object(
            {
                "results": _array(
                    _ref("ExperimentResult"),
                    "Результаты всех прогонов (алгоритм × seed).",
                    [],
                ),
                "summary": _array(
                    _ref("ExperimentSummary"),
                    "Агрегированный summary по каждому алгоритму.",
                    [],
                ),
            },
            "Результаты batch-эксперимента и агрегированный summary.",
            required=["results", "summary"],
            example={
                "results": [
                    {
                        "algorithm": "greedy",
                        "seed": 42,
                        "fitness": 2.4,
                        "feasible": True,
                        "n_visited": 4,
                        "elapsed_sec": 0.02,
                        "iterations": 1,
                    }
                ],
                "summary": [
                    {
                        "algorithm": "greedy",
                        "mean_fitness": 2.4,
                        "std_fitness": 0.05,
                        "best_fitness": 2.45,
                        "mean_n_visited": 4.0,
                        "mean_elapsed_sec": 0.02,
                        "feasibility_rate": 1.0,
                    }
                ],
            },
        ),
        # ------------------------------------------------------------------
        # Legacy CSV-backed entities
        # ------------------------------------------------------------------
        "Attraction": _object(
            {
                "id": _prop("string", "Идентификатор достопримечательности.", "124"),
                "name": _prop("string", "Название.", "Казанский Кремль"),
                "description": _prop("string", "Описание.", "Историко-архитектурный комплекс в центре Казани."),
                "coordinates": _prop("string", "Координаты строкой \"lat, lon\".", "55.798889, 49.105556"),
                "photo": _prop("string", "Имя файла фотографии.", "kazan_kremlin.jpg"),
                "video": _prop("string", "Ссылка на видео.", "https://youtu.be/PUc856NntXc"),
                "audio_guide": _prop("string", "Текст аудиогида.", "Казанский Кремль — объект Всемирного наследия ЮНЕСКО."),
                "visit_mode": _prop("string", "Режим посещения.", "пеший"),
                "working_hours": _prop("string", "Часы работы.", "08:00-22:00"),
                "contacts": _prop("string", "Контакты.", "+7 (843) 567-80-00"),
                "price": _prop("string", "Тип цены: free или paid.", "free", enum=["free", "paid"]),
                "price_text": _prop("string", "Цена текстом.", "Бесплатно"),
                "era": _prop("string", "Эпоха.", "XVI век"),
                "region": _prop("string", "Код региона.", "tatarstan"),
                "category": _prop("string", "Категория объекта.", "fortresses"),
            },
            "Достопримечательность из data/attractions.csv.",
            required=[
                "id",
                "name",
                "description",
                "coordinates",
                "photo",
                "video",
                "audio_guide",
                "visit_mode",
                "working_hours",
                "contacts",
                "price",
                "price_text",
                "era",
                "region",
                "category",
            ],
            example=ATTRACTION_EXAMPLE,
        ),
        "NearbyAttraction": {
            "description": "Достопримечательность рядом с точкой: поля Attraction плюс distance.",
            "allOf": [
                {"$ref": "#/components/schemas/Attraction"},
                _object(
                    {
                        "distance": _prop(
                            "number", "Расстояние от запрошенной точки, км (1 знак).", 0.0
                        )
                    },
                    "Дополнительное поле distance.",
                    required=["distance"],
                ),
            ],
            "example": NEARBY_ATTRACTION_EXAMPLE,
        },
        "Route": _object(
            {
                "id": _prop("string", "Идентификатор маршрута.", "1"),
                "name": _prop("string", "Название маршрута.", "Казанский Кремль"),
                "type": _prop("string", "Тип маршрута.", "walking"),
                "duration": _prop("string", "Длительность (код).", "day"),
                "duration_text": _prop("string", "Длительность текстом.", "1 день"),
                "description": _prop("string", "Описание маршрута.", "Пешеходный маршрут по центру Казани."),
                "distance": _prop("string", "Дистанция.", "3 км"),
                "difficulty": _prop("string", "Сложность.", "лёгкая"),
                "transport": _prop("string", "Транспорт.", "foot"),
                "points": _prop("string", "Описание точек маршрута.", "Казанский Кремль, ул. Баумана"),
                "region": _prop("string", "Код региона.", "tatarstan"),
                "attraction_ids": _prop("string", "Идентификаторы достопримечательностей.", "124,131"),
                "photo": _prop("string", "Имя файла фотографии.", "kazan_kremlin.jpg"),
                "audio_guide": _prop("string", "Текст аудиогида.", ""),
            },
            "Готовый маршрут из data/routes.csv.",
            required=[
                "id",
                "name",
                "type",
                "duration",
                "duration_text",
                "description",
                "distance",
                "difficulty",
                "transport",
                "points",
                "region",
                "attraction_ids",
                "photo",
                "audio_guide",
            ],
            example={
                "id": "1",
                "name": "Казанский Кремль",
                "type": "walking",
                "duration": "day",
                "duration_text": "1 день",
                "description": "Пешеходный маршрут по центру Казани.",
                "distance": "3 км",
                "difficulty": "лёгкая",
                "transport": "foot",
                "points": "Казанский Кремль, ул. Баумана",
                "region": "tatarstan",
                "attraction_ids": "124,131",
                "photo": "kazan_kremlin.jpg",
                "audio_guide": "",
            },
        ),
        "Civilization": _object(
            {
                "id": _prop("string", "Идентификатор цивилизации.", "1"),
                "name": _prop("string", "Название.", "Волжская Булгария"),
                "period": _prop("string", "Период существования.", "X–XIII века"),
                "description": _prop("string", "Описание.", "Историческое государство в Среднем Поволжье."),
                "territory": _prop("string", "Территория.", "Среднее Поволжье"),
                "key_sites": _prop("string", "Ключевые памятники.", "Болгар, Биляр"),
                "sources": _prop("string", "Источники.", "Летописи, археологические данные"),
                "literature": _prop("string", "Литература.", "Список публикаций"),
                "photo": _prop("string", "Имя файла фотографии.", "volga_bulgaria.jpg"),
            },
            "Историческая цивилизация из data/civilizations.csv.",
            required=[
                "id",
                "name",
                "period",
                "description",
                "territory",
                "key_sites",
                "sources",
                "literature",
                "photo",
            ],
            example={
                "id": "1",
                "name": "Волжская Булгария",
                "period": "X–XIII века",
                "description": "Историческое государство в Среднем Поволжье.",
                "territory": "Среднее Поволжье",
                "key_sites": "Болгар, Биляр",
                "sources": "Летописи, археологические данные",
                "literature": "Список публикаций",
                "photo": "volga_bulgaria.jpg",
            },
        ),
        "Region": _object(
            {
                "description": _prop("string", "Краткое описание региона.", "Республика Татарстан — субъект РФ."),
                "video": _prop("string", "Ссылка на видео о регионе.", "https://youtu.be/2y5eOXkAbcQ"),
                "gallery": _array(
                    {"type": "string"},
                    "Список файлов галереи.",
                    ["tatarstan_1.jpg", "tatarstan_2.jpg"],
                ),
                "capital": _prop("string", "Столица и крупные города.", "Столица — город Казань."),
                "population": _prop("string", "Население.", "Около 4 016 600 человек."),
                "geography": _prop("string", "География.", "Расположен в центре Европейской части России."),
                "climate": _prop("string", "Климат.", "Умеренно-континентальный."),
                "history": _prop("string", "История.", "Первые поселения появились в эпоху палеолита."),
            },
            "Справочные сведения о регионе из data/regions_detail.csv.",
            required=[
                "description",
                "video",
                "gallery",
                "capital",
                "population",
                "geography",
                "climate",
                "history",
            ],
            example={
                "description": "Республика Татарстан — субъект РФ.",
                "video": "https://youtu.be/2y5eOXkAbcQ",
                "gallery": ["tatarstan_1.jpg", "tatarstan_2.jpg"],
                "capital": "Столица — город Казань.",
                "population": "Около 4 016 600 человек.",
                "geography": "Расположен в центре Европейской части России.",
                "climate": "Умеренно-континентальный.",
                "history": "Первые поселения появились в эпоху палеолита.",
            },
        ),
        "Comment": _object(
            {
                "id": _prop("integer", "Идентификатор комментария.", 1),
                "type": _prop("string", "Тип объекта.", "attraction"),
                "target_id": _prop("string", "Идентификатор объекта.", "124"),
                "author": _prop("string", "Автор комментария.", "Гость"),
                "text": _prop("string", "Текст комментария.", "Отличное место!"),
                "photo": _prop(
                    "string",
                    "Имя сохранённого файла фото или null.",
                    None,
                    nullable=True,
                ),
                "timestamp": _prop("string", "ISO-время создания.", "2026-01-01T12:00:00"),
            },
            "Комментарий пользователя из data/comments.csv.",
            required=["id", "type", "target_id", "author", "text", "photo", "timestamp"],
            example={
                "id": 1,
                "type": "attraction",
                "target_id": "124",
                "author": "Гость",
                "text": "Отличное место, обязательно вернусь!",
                "photo": None,
                "timestamp": "2026-01-01T12:00:00",
            },
        ),
        # ------------------------------------------------------------------
        # Legacy request/response models
        # ------------------------------------------------------------------
        "RatingRequest": _object(
            {
                "question": _prop("string", "Вопрос пользователя.", "Какие музеи посетить в Казани?"),
                "answer": _prop("string", "Оценённый ответ ассистента.", "В Казани стоит посетить..."),
                "relevance": _prop("string", "Оценка релевантности.", "5"),
                "accuracy": _prop("string", "Оценка точности.", "5"),
                "completeness": _prop("string", "Оценка полноты.", "4"),
                "clarity": _prop("string", "Оценка понятности.", "5"),
                "usefulness": _prop("string", "Оценка полезности.", "5"),
                "user_id": _prop("string", "Идентификатор пользователя.", "anonymous", default="anonymous"),
            },
            "Семь обязательных полей оценки ответа RAG-сервиса.",
            required=[
                "question",
                "answer",
                "relevance",
                "accuracy",
                "completeness",
                "clarity",
                "usefulness",
            ],
            example={
                "question": "Какие музеи посетить в Казани?",
                "answer": "В Казани стоит посетить музей-заповедник Казанский Кремль...",
                "relevance": "5",
                "accuracy": "5",
                "completeness": "4",
                "clarity": "5",
                "usefulness": "5",
            },
        ),
        "RatingResponse": _object(
            {"status": _prop("string", "Статус сохранения.", "ok")},
            "Подтверждение сохранения оценки.",
            required=["status"],
            example={"status": "ok"},
        ),
        "AudioRequest": _object(
            {
                "text": _prop("string", "Текст для синтеза речи.", "Казанский Кремль — главная достопримечательность города."),
                "lang": _prop("string", "Язык синтеза (gTTS), по умолчанию ru.", "ru", default="ru"),
            },
            "Запрос на синтез аудиогида.",
            required=["text"],
            example={"text": "Казанский Кремль — главная достопримечательность города.", "lang": "ru"},
        ),
        "AudioResponse": _object(
            {"audio_url": _prop("string", "Относительный URL аудиофайла.", "/audio/audio_example_ru.mp3")},
            "Ссылка на сгенерированный аудиофайл.",
            required=["audio_url"],
            example={"audio_url": "/audio/audio_example_ru.mp3"},
        ),
        "QuestionRequest": _object(
            {
                "question": _prop("string", "Вопрос к RAG-ассистенту.", "Расскажи о Волжской Булгарии"),
                "lang": _prop("string", "Язык ответа, по умолчанию ru.", "ru", default="ru"),
            },
            "Вопрос к RAG-сервису.",
            required=["question"],
            example={"question": "Расскажи о Волжской Булгарии", "lang": "ru"},
        ),
        "QuestionResponse": _object(
            {"answer": _prop("string", "Текст ответа ассистента.", "Волжская Булгария — историческое государство...")},
            "Ответ RAG-ассистента.",
            required=["answer"],
            example={"answer": "Волжская Булгария — историческое государство..."},
        ),
        "NearbyRequest": _object(
            {
                "latitude": _prop("number", "Широта точки.", 55.7963, minimum=-90, maximum=90),
                "longitude": _prop("number", "Долгота точки.", 49.1088, minimum=-180, maximum=180),
                "lang": _prop("string", "Язык перевода name/description, по умолчанию ru.", "ru", default="ru"),
            },
            "Координаты для поиска достопримечательностей рядом.",
            required=["latitude", "longitude"],
            example={"latitude": 55.7963, "longitude": 49.1088, "lang": "ru"},
        ),
        "GenerateRouteRequest": _object(
            {
                "region": _prop("string", "Код региона.", "tatarstan"),
                "type": _prop("string", "Тип маршрута.", "walking"),
                "duration": _prop("string", "Длительность.", "day"),
            },
            "Параметры генерации тематического маршрута.",
            required=["region", "type", "duration"],
            example={"region": "tatarstan", "type": "walking", "duration": "day"},
        ),
        "GenerateRouteResponse": _object(
            {
                "name": _prop("string", "Название маршрута.", "Пеший маршрут (1 день)"),
                "description": _prop("string", "Описание маршрута.", "Маршрут продолжительностью 1 день по достопримечательностям региона."),
                "type": _prop("string", "Тип маршрута.", "walking"),
                "duration": _prop("string", "Длительность.", "day"),
                "points": _array(_ref("Attraction"), "Подобранные достопримечательности.", [ATTRACTION_EXAMPLE]),
            },
            "Черновик тематического маршрута, собранный из достопримечательностей региона.",
            required=["name", "description", "type", "duration", "points"],
            example={
                "name": "Пеший маршрут (1 день)",
                "description": "Маршрут продолжительностью 1 день по достопримечательностям региона.",
                "type": "walking",
                "duration": "day",
                "points": [ATTRACTION_EXAMPLE],
            },
        ),
        "StatusResponse": _object(
            {
                "rag_available": _prop("boolean", "Доступен ли RAG-сервис.", True),
                "status": _prop("string", "Статус сервиса.", "ok"),
            },
            "Состояние сервиса и доступность RAG.",
            required=["rag_available", "status"],
            example={"rag_available": True, "status": "ok"},
        ),
    }
    return schemas


__all__ = ["build_schemas"]
