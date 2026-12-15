"""Translation with a thread-safe, bounded LRU cache (instance-owned)."""

from __future__ import annotations

import logging
import threading
from typing import Any, Dict, OrderedDict, Sequence, Tuple

logger = logging.getLogger(__name__)


class TranslationService:
    """Translate Russian strings on demand and cache recent results."""

    DEFAULT_MAX_CACHE_SIZE = 512

    def __init__(self, max_cache_size: int = DEFAULT_MAX_CACHE_SIZE) -> None:
        self._max_cache_size = max(1, max_cache_size)
        self._cache: OrderedDict[Tuple[str, str], str] = OrderedDict()
        self._lock = threading.Lock()

    def translate_text(self, text: str, lang: str) -> str:
        """Translate ``text`` to ``lang``; failures return the original text."""
        if not text or not lang or lang == "ru":
            return text

        key = (text, lang)
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                return cached

        try:
            from deep_translator import GoogleTranslator

            translated = GoogleTranslator(source="ru", target=lang).translate(text)
        except Exception as exc:
            logger.error("Translation error for %s: %s", lang, exc)
            return text

        if not isinstance(translated, str):
            translated = str(translated)
        with self._lock:
            self._cache[key] = translated
            self._cache.move_to_end(key)
            while len(self._cache) > self._max_cache_size:
                self._cache.popitem(last=False)
        return translated

    def translate_payload(
        self, payload: Any, fields: Sequence[str], lang: str
    ) -> Any:
        """Return a copy of a dict/list payload with selected fields translated.

        Field paths may use dots for nesting (e.g. ``points.name``); lists at
        any level are traversed element by element.
        """
        if not fields or not lang or lang == "ru":
            return payload
        if isinstance(payload, list):
            return [self.translate_payload(item, fields, lang) for item in payload]
        if not isinstance(payload, dict):
            return payload

        result: Dict[str, Any] = {
            key: (
                self.translate_payload(value, fields, lang)
                if isinstance(value, (dict, list))
                else value
            )
            for key, value in payload.items()
        }
        for path in fields:
            self._translate_at_path(result, path.split("."), lang)
        return result

    def _translate_at_path(
        self, node: Any, parts: Sequence[str], lang: str
    ) -> None:
        if isinstance(node, list):
            for item in node:
                self._translate_at_path(item, parts, lang)
            return
        if not isinstance(node, dict) or not parts:
            return

        key = parts[0]
        if len(parts) == 1:
            value = node.get(key)
            if isinstance(value, str) and value:
                node[key] = self.translate_text(value, lang)
        else:
            self._translate_at_path(node.get(key), parts[1:], lang)
