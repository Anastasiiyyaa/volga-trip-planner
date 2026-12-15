"""HTTP presentation helpers shared by API blueprints.

``translate_fields`` keeps translation loops out of individual routes: it
translates the listed (optionally dotted, e.g. ``points.name``) fields of the
payload returned by a view and serialises it to JSON.
"""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Tuple, TypeVar, cast

from flask import Response, current_app, jsonify, request

from utils.logging import get_logger

logger = get_logger("api.translation")
View = TypeVar("View", bound=Callable[..., Any])


def _language_from_request() -> str:
    """Read ``lang`` from a JSON body first, then from the query string."""
    body = request.get_json(silent=True)
    if isinstance(body, dict) and body.get("lang"):
        return str(body["lang"])
    query_lang = request.args.get("lang")
    return str(query_lang) if query_lang else "ru"


def _split_result(result: Any) -> Tuple[Any, Tuple[Any, ...]]:
    """Split a Flask view result into payload and (status, headers) extras."""
    if isinstance(result, tuple):
        return result[0], result[1:]
    return result, ()


def _jsonify_result(payload: Any, extras: Tuple[Any, ...]) -> Any:
    """Serialise a payload while preserving status codes and headers."""
    if isinstance(payload, Response):
        return payload if not extras else (payload,) + extras
    response = jsonify(payload)
    return response if not extras else (response,) + extras


def translate_fields(*fields: str) -> Callable[[View], View]:
    """Translate selected fields in a view's JSON payload.

    The target language is taken from the current request. When no translation
    is needed the payload is serialised unchanged.
    """

    def decorator(view: View) -> View:
        @wraps(view)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = view(*args, **kwargs)
            payload, extras = _split_result(result)
            if isinstance(payload, Response):
                return result

            lang = _language_from_request()
            if not lang or lang == "ru" or not fields:
                return _jsonify_result(payload, extras)

            services = current_app.extensions.get("services")
            translator = getattr(services, "translation", None)
            if translator is None:
                logger.warning("Translation service is not available")
                return _jsonify_result(payload, extras)

            translated = translator.translate_payload(payload, fields, lang)
            return _jsonify_result(translated, extras)

        return cast(View, wrapper)

    return decorator
