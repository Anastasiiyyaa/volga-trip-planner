"""OpenAPI 3 definitions for the Stage C route optimisation endpoints."""

from __future__ import annotations

from typing import Any, Dict

from api.openapi_common import (
    error_response,
    json_request_body,
    json_response,
)

OPTIMIZE_REQUEST_EXAMPLE: Dict[str, Any] = {
    "budget": 5000,
    "time_limit": 480,
    "mode": "balanced",
    "transport": "car",
    "start_point": [55.7963, 49.1088],
    "start_time": 540,
    "start_weekday": 0,
    "current_season": "s",
    "preferences": {"museums": 0.8, "ancient_sites": 0.6, "churches": 0.4},
    "weather_override": "clear",
    "algorithm": "greedy",
    "seed": 42,
}

ROUTE_PATHS: Dict[str, Dict[str, Any]] = {
    "/api/route/optimize": {
        "post": {
            "tags": ["route"],
            "summary": "Оптимизировать туристический маршрут",
            "description": (
                "Строит маршрут по профилю пользователя (бюджет, лимит времени, "
                "интересы, транспорт, сезон, семейные и возрастные ограничения). "
                "Учитывает погоду (Open-Meteo с кэшем или ручной override) и пробки "
                "(зонально-часовые коэффициенты и ручные триггеры). "
                "Возвращает RouteResponse с точками маршрута, метриками и отладочным meta."
            ),
            "requestBody": json_request_body("RouteRequest", OPTIMIZE_REQUEST_EXAMPLE),
            "responses": {
                "200": json_response("Маршрут успешно построен", "RouteResponse"),
                "400": error_response(
                    "Невалидные поля: budget < 0, time_limit <= 0, transport не из "
                    "{car, foot}, force_rain/force_traffic без start_point и т.п."
                ),
                "422": error_response(
                    "Алгоритм не найден; в теле передан список available и available_algorithms."
                ),
                "500": error_response("Внутренняя ошибка сервера (записывается в лог)."),
            },
        }
    },
    "/api/route/replan": {
        "post": {
            "tags": ["route"],
            "summary": "Перестроить маршрут из текущей позиции",
            "description": (
                "Пересобирает маршрут из current_position с исключением visited_ids. "
                "Остальные поля совпадают с RouteRequest. "
                "В meta добавляются replan=true, visited_ids, current_position и replan_reason; "
                "первое плечо считается от current_position."
            ),
            "requestBody": json_request_body(
                "ReplanRequest",
                {
                    **OPTIMIZE_REQUEST_EXAMPLE,
                    "current_position": [55.799444, 49.104167],
                    "visited_ids": [124, 131],
                    "replan_reason": "manual",
                },
            ),
            "responses": {
                "200": json_response(
                    "Новый маршрут от current_position без посещённых объектов",
                    "RouteResponse",
                ),
                "400": error_response(
                    "Невалидные поля или отсутствует current_position."
                ),
                "422": error_response("Алгоритм не найден; передан список доступных."),
                "500": error_response("Внутренняя ошибка сервера (записывается в лог)."),
            },
        }
    },
    "/api/route/algorithms": {
        "get": {
            "tags": ["route"],
            "summary": "Список доступных алгоритмов оптимизации",
            "description": (
                "Возвращает зарегистрированные алгоритмы (greedy, random_search) "
                "с описанием и параметрами запуска. Используется для валидации "
                "поля algorithm и выбора алгоритма в UI."
            ),
            "responses": {
                "200": json_response(
                    "Список алгоритмов и их параметров", "AlgorithmsResponse"
                ),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/route/mark-visited": {
        "post": {
            "tags": ["route"],
            "summary": "Отметить посещение объекта и проверить опоздание",
            "description": (
                "Сравнивает фактическое время прибытия с плановым arrival_time последнего "
                "плана: deviation_min = actual_arrival_time_min - planned. "
                "Если отклонение больше LATE_ARRIVAL_THRESHOLD_MIN, передан base_request, "
                "replan_if_late=true и AUTO_REPLAN_ENABLED=true, запускается replan с "
                "причиной time_deviation. Иначе возвращаются только visited_ids и решение."
            ),
            "requestBody": json_request_body(
                "MarkVisitedRequest",
                {
                    "attraction_id": 124,
                    "actual_arrival_time_min": 45,
                    "current_position": [55.799444, 49.104167],
                    "replan_if_late": True,
                    "base_request": OPTIMIZE_REQUEST_EXAMPLE,
                },
            ),
            "responses": {
                "200": json_response(
                    "Решение об отклонении и, при необходимости, новый маршрут",
                    "MarkVisitedResponse",
                ),
                "400": error_response(
                    "Неизвестный attraction_id, отрицательное время или отсутствует "
                    "current_position при необходимом перестроении."
                ),
                "500": error_response("Внутренняя ошибка сервера (записывается в лог)."),
            },
        }
    },
    "/api/route/trigger": {
        "post": {
            "tags": ["route"],
            "summary": "Ручной триггер дождя, пробки или опоздания",
            "description": (
                "Ставит временный override в памяти процесса: rain (дождь), traffic "
                "(пробка с множителем factor) или late (только запись в лог). "
                "TTL задаётся в минутах; повторный триггер в той же точке перезаписывает "
                "значение. Эндпоинт никогда не перестраивает маршрут автоматически."
            ),
            "requestBody": json_request_body(
                "TriggerRequest",
                {
                    "kind": "rain",
                    "position": [55.7963, 49.1088],
                    "factor": 2.0,
                    "ttl_min": 60,
                },
            ),
            "responses": {
                "200": json_response(
                    "Триггер применён; возвращены активные override'ы и expires_at",
                    "TriggerResponse",
                ),
                "400": error_response(
                    "Неизвестный kind, невалидная позиция, factor <= 0 или ttl_min < 0."
                ),
                "500": error_response("Внутренняя ошибка сервера (записывается в лог)."),
            },
        }
    },
    "/api/route/overrides": {
        "get": {
            "tags": ["route"],
            "summary": "Активные ручные override'ы дождя и пробок",
            "description": (
                "Перед возвратом удаляет истёкшие записи (sweep) и отдаёт снимок "
                "активных точек дождя и пробок. Координаты округлены до 3 знаков "
                "(~100 м), дождь и пробка в одной точке хранятся независимо."
            ),
            "responses": {
                "200": json_response(
                    "Снимок активных override'ов", "OverridesResponse"
                ),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
}

__all__ = ["ROUTE_PATHS"]
