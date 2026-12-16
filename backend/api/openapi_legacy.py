"""OpenAPI 3 definitions for the legacy (pre-Stage C) HTTP endpoints."""

from __future__ import annotations

from typing import Any, Dict

from api.openapi_common import (
    error_response,
    json_request_body,
    json_response,
    path_param,
    query_param,
    schema_ref,
)

_LANG_QUERY = query_param(
    "lang",
    "Язык ответа (перевод полей через translate_fields), по умолчанию ru.",
    example="ru",
)

_COMMENT_MULTIPART_BODY: Dict[str, Any] = {
    "required": True,
    "content": {
        "multipart/form-data": {
            "schema": {
                "type": "object",
                "required": ["type", "target_id", "text"],
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Тип объекта комментирования (attraction, route, ...).",
                        "example": "attraction",
                    },
                    "target_id": {
                        "type": "string",
                        "description": "Идентификатор объекта.",
                        "example": "124",
                    },
                    "author": {
                        "type": "string",
                        "description": "Имя автора; по умолчанию «Гость».",
                        "example": "Гость",
                    },
                    "text": {
                        "type": "string",
                        "description": "Текст комментария.",
                        "example": "Отличное место, обязательно вернусь!",
                    },
                    "photo": {
                        "type": "string",
                        "format": "binary",
                        "description": "Необязательное фото (jpg/jpeg/png/gif/webp).",
                    },
                },
            }
        }
    },
}

LEGACY_PATHS: Dict[str, Dict[str, Any]] = {
    "/api/attractions": {
        "get": {
            "tags": ["attractions"],
            "summary": "Список достопримечательностей",
            "description": (
                "Возвращает достопримечательности из data/attractions.csv с "
                "необязательной фильтрацией по региону, категории и типу цены. "
                "Поля name, description, era, price_text, working_hours, contacts "
                "переводятся на язык lang (по умолчанию ru)."
            ),
            "parameters": [
                query_param("region", "Код региона (например, tatarstan).", example="tatarstan"),
                query_param("category", "Категория объекта (например, museums).", example="museums"),
                query_param(
                    "price",
                    "Тип цены: free или paid; any — без фильтра.",
                    example="free",
                ),
                _LANG_QUERY,
            ],
            "responses": {
                "200": json_response(
                    "Массив достопримечательностей",
                    {"type": "array", "items": schema_ref("Attraction")},
                ),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/attractions/{attr_id}": {
        "get": {
            "tags": ["attractions"],
            "summary": "Достопримечательность по id",
            "description": (
                "Возвращает одну достопримечательность по её идентификатору из "
                "CSV. Дополнительно переводится поле audio_guide; при отсутствии "
                "записи возвращается 404."
            ),
            "parameters": [
                path_param("attr_id", "Идентификатор достопримечательности.", example="124"),
                _LANG_QUERY,
            ],
            "responses": {
                "200": json_response("Найденная достопримечательность", "Attraction"),
                "404": error_response("Attraction not found."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/routes": {
        "get": {
            "tags": ["routes"],
            "summary": "Список готовых маршрутов",
            "description": (
                "Возвращает готовые маршруты из data/routes.csv с фильтрацией "
                "по региону и типу маршрута (без учёта регистра). Поля "
                "name, description, duration_text, distance, difficulty, "
                "transport, points, audio_guide переводятся на язык lang."
            ),
            "parameters": [
                query_param("region", "Код региона.", example="tatarstan"),
                query_param(
                    "type",
                    "Тип маршрута (например, walking, cycling, religion).",
                    example="walking",
                ),
                _LANG_QUERY,
            ],
            "responses": {
                "200": json_response(
                    "Массив готовых маршрутов",
                    {"type": "array", "items": schema_ref("Route")},
                ),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/routes/{route_id}": {
        "get": {
            "tags": ["routes"],
            "summary": "Готовый маршрут по id",
            "description": (
                "Возвращает один готовый маршрут по идентификатору из "
                "routes.csv; при отсутствии записи возвращается 404."
            ),
            "parameters": [
                path_param("route_id", "Идентификатор маршрута.", example="1"),
                _LANG_QUERY,
            ],
            "responses": {
                "200": json_response("Найденный маршрут", "Route"),
                "404": error_response("Route not found."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/civilizations": {
        "get": {
            "tags": ["civilizations"],
            "summary": "Список цивилизаций Поволжья",
            "description": (
                "Возвращает все исторические цивилизации из "
                "data/civilizations.csv. Текстовые поля переводятся на язык lang."
            ),
            "parameters": [_LANG_QUERY],
            "responses": {
                "200": json_response(
                    "Массив цивилизаций",
                    {"type": "array", "items": schema_ref("Civilization")},
                ),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/civilizations/{civ_id}": {
        "get": {
            "tags": ["civilizations"],
            "summary": "Цивилизация по id",
            "description": (
                "Возвращает одну цивилизацию по идентификатору; при отсутствии "
                "записи возвращается 404."
            ),
            "parameters": [
                path_param("civ_id", "Идентификатор цивилизации.", example="1"),
                _LANG_QUERY,
            ],
            "responses": {
                "200": json_response("Найденная цивилизация", "Civilization"),
                "404": error_response("Civilization not found."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/regions/{region_id}": {
        "get": {
            "tags": ["regions"],
            "summary": "Справочная информация о регионе",
            "description": (
                "Возвращает описание, столицу, население, географию, климат и "
                "историю региона из data/regions_detail.csv. Текстовые поля "
                "переводятся на язык lang; неизвестный регион даёт 404."
            ),
            "parameters": [
                path_param("region_id", "Код региона.", example="tatarstan"),
                _LANG_QUERY,
            ],
            "responses": {
                "200": json_response("Сведения о регионе", "Region"),
                "404": error_response("Region not found."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/comments": {
        "get": {
            "tags": ["comments"],
            "summary": "Комментарии к объекту",
            "description": (
                "Возвращает комментарии из data/comments.csv для указанной пары "
                "type/id. Оба параметра обязательны; без них возвращается 400."
            ),
            "parameters": [
                query_param(
                    "type",
                    "Тип объекта (attraction, route, ...).",
                    required=True,
                    example="attraction",
                ),
                query_param(
                    "id",
                    "Идентификатор объекта.",
                    required=True,
                    example="124",
                ),
            ],
            "responses": {
                "200": json_response(
                    "Массив комментариев",
                    {"type": "array", "items": schema_ref("Comment")},
                ),
                "400": error_response("Missing type or id."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        },
        "post": {
            "tags": ["comments"],
            "summary": "Добавить комментарий (multipart/form-data)",
            "description": (
                "Создаёт комментарий и при наличии файла photo сохраняет его в "
                "uploads/comments (разрешены jpg/jpeg/png/gif/webp). Обязательны "
                "поля type, target_id и text; ответ — созданный комментарий "
                "со статусом 201."
            ),
            "requestBody": _COMMENT_MULTIPART_BODY,
            "responses": {
                "201": json_response("Комментарий создан", "Comment"),
                "400": error_response("Missing required fields."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        },
    },
    "/api/rate-answer": {
        "post": {
            "tags": ["ratings"],
            "summary": "Оценить ответ RAG-сервиса",
            "description": (
                "Сохраняет оценку ответа ассистента в data/ratings.csv с "
                "ISO-меткой времени. Обязательны семь полей: question, answer "
                "и пять оценок; user_id необязателен (по умолчанию anonymous)."
            ),
            "requestBody": json_request_body(
                "RatingRequest",
                {
                    "question": "Какие музеи посетить в Казани?",
                    "answer": "В Казани стоит посетить музей-заповедник Казанский Кремль...",
                    "relevance": "5",
                    "accuracy": "5",
                    "completeness": "4",
                    "clarity": "5",
                    "usefulness": "5",
                },
            ),
            "responses": {
                "200": json_response(
                    "Оценка сохранена",
                    "RatingResponse",
                    example={"status": "ok"},
                ),
                "400": error_response("Missing fields."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/audio": {
        "post": {
            "tags": ["audio"],
            "summary": "Синтезировать аудиогид (text-to-speech)",
            "description": (
                "Генерирует mp3 через gTTS и возвращает относительный URL файла "
                "в /audio/<filename>. Поле text обязательно, lang по умолчанию ru. "
                "При ошибке синтеза возвращается 500."
            ),
            "requestBody": json_request_body(
                "AudioRequest",
                {"text": "Казанский Кремль — главная достопримечательность города.", "lang": "ru"},
            ),
            "responses": {
                "200": json_response(
                    "Аудиофайл готов",
                    "AudioResponse",
                    example={"audio_url": "/audio/audio_example_ru.mp3"},
                ),
                "400": error_response("Text required."),
                "500": error_response("Audio generation failed."),
            },
        }
    },
    "/api/question": {
        "post": {
            "tags": ["rag"],
            "summary": "Задать вопрос RAG-ассистенту",
            "description": (
                "Передаёт вопрос в RAG-сервис (GigaChat + FAISS) и возвращает "
                "текстовый ответ; поле lang задаёт язык перевода ответа. "
                "Если RAG не инициализирован — 503, при ошибке генерации — 500."
            ),
            "requestBody": json_request_body(
                "QuestionRequest",
                {"question": "Расскажи о Волжской Булгарии", "lang": "ru"},
            ),
            "responses": {
                "200": json_response(
                    "Ответ ассистента",
                    "QuestionResponse",
                    example={"answer": "Волжская Булгария — историческое государство..."},
                ),
                "400": error_response("Question required."),
                "500": error_response("Failed to get answer."),
                "503": error_response("RAG service unavailable."),
            },
        }
    },
    "/api/nearby": {
        "post": {
            "tags": ["attractions"],
            "summary": "Достопримечательности рядом с точкой",
            "description": (
                "Возвращает до ближайших (до 10) достопримечательностей в "
                "радиусе 50 км от координат, отсортированных по расстоянию; "
                "к каждому объекту добавляется distance в километрах (1 знак)."
            ),
            "requestBody": json_request_body(
                "NearbyRequest",
                {"latitude": 55.7963, "longitude": 49.1088, "lang": "ru"},
            ),
            "responses": {
                "200": json_response(
                    "Ближайшие достопримечательности с полем distance",
                    {"type": "array", "items": schema_ref("NearbyAttraction")},
                ),
                "400": error_response("Latitude and longitude required."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/generate-route": {
        "post": {
            "tags": ["routes"],
            "summary": "Сгенерировать тематический маршрут",
            "description": (
                "Подбирает до 5 достопримечательностей региона по типу маршрута "
                "и длительности и возвращает черновик маршрута с названием и "
                "описанием. Обязательны region, type и duration; если в регионе "
                "нет объектов — 400."
            ),
            "requestBody": json_request_body(
                "GenerateRouteRequest",
                {"region": "tatarstan", "type": "walking", "duration": "day"},
            ),
            "responses": {
                "200": json_response("Черновик тематического маршрута", "GenerateRouteResponse"),
                "400": error_response("Missing parameters / Cannot generate route."),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
    "/api/status": {
        "get": {
            "tags": ["system"],
            "summary": "Состояние сервиса",
            "description": (
                "Служебная проверка работоспособности: возвращает status=ok и "
                "признак доступности RAG-сервиса (rag_available)."
            ),
            "responses": {
                "200": json_response(
                    "Сервис работает",
                    "StatusResponse",
                    example={"rag_available": True, "status": "ok"},
                ),
                "500": error_response("Внутренняя ошибка сервера."),
            },
        }
    },
}

__all__ = ["LEGACY_PATHS"]
