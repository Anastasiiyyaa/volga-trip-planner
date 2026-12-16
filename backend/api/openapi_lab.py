"""OpenAPI 3 definitions for the laboratory experiment endpoint."""

from __future__ import annotations

from typing import Any, Dict

from api.openapi_common import (
    error_response,
    json_request_body,
    json_response,
)
from api.openapi_route import OPTIMIZE_REQUEST_EXAMPLE

LAB_PATHS: Dict[str, Dict[str, Any]] = {
    "/api/lab/experiment": {
        "post": {
            "tags": ["lab"],
            "summary": "Запустить batch-эксперимент по алгоритмам",
            "description": (
                "Прогоняет каждый из перечисленных алгоритмов на runs сидах "
                "(seed, seed+1, …) и возвращает результаты по каждому запуску "
                "и агрегированный summary (mean/std/best fitness, feasibility_rate). "
                "Доступно только при APP_ROLE=researcher (иначе 403); "
                "runs должен быть в диапазоне 1..50, неизвестный алгоритм даёт 422."
            ),
            "requestBody": json_request_body(
                "ExperimentRequest",
                {
                    "base": OPTIMIZE_REQUEST_EXAMPLE,
                    "algorithms": ["greedy", "random_search"],
                    "runs": 3,
                },
            ),
            "responses": {
                "200": json_response(
                    "Результаты прогонов и агрегированный summary",
                    "ExperimentResponse",
                ),
                "400": error_response(
                    "Невалидное тело запроса: нет base, пустой algorithms, "
                    "runs <= 0 или runs > 50, невалидные поля base."
                ),
                "403": error_response(
                    "Эндпоинт доступен только при APP_ROLE=researcher "
                    "(в production роль tourist возвращает 403)."
                ),
                "422": error_response(
                    "Один из алгоритмов не найден; в теле передан список available."
                ),
                "500": error_response("Внутренняя ошибка сервера (записывается в лог)."),
            },
        }
    }
}

__all__ = ["LAB_PATHS"]
