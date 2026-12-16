"""Weather lookup with manual override, caching and Open-Meteo fallback.

Weather is applied to ``UtilityCalculator`` via ``K_weather`` (see
``core/utility.py``); this service only resolves the weather status for a
point: ``'clear' | 'rain' | 'unknown'``.

Priority:
1. Manual override stored in ``TrafficOverrides`` (``'rain'``);
2. In-memory cache (TTL 2 hours by default);
3. Open-Meteo forecast API (max precipitation probability in the next 2h).

Any network or parsing error is logged as a warning and yields ``'unknown'``;
the service never raises to the caller. ``'unknown'`` is treated as ``'clear'``
by the utility calculator (``K_weather = 1.0``).
"""

from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import config

from core.traffic import TrafficOverrides

logger = logging.getLogger(__name__)

DEFAULT_WEATHER_API_BASE = "https://api.open-meteo.com/v1/forecast"
DEFAULT_CACHE_TTL_SEC = 7200
DEFAULT_RAIN_THRESHOLD = 0.6
DEFAULT_TIMEOUT_SEC = 5.0


class WeatherService:
    """Resolve weather status with override -> cache -> Open-Meteo priority."""

    def __init__(
        self,
        cache_ttl_sec: int = DEFAULT_CACHE_TTL_SEC,
        rain_threshold: float = DEFAULT_RAIN_THRESHOLD,
        timeout_sec: float = DEFAULT_TIMEOUT_SEC,
        overrides: Optional[TrafficOverrides] = None,
        api_base: Optional[str] = None,
    ) -> None:
        self.cache_ttl_sec: float = float(cache_ttl_sec)
        self.rain_threshold: float = float(rain_threshold)
        self.timeout_sec: float = float(timeout_sec)
        self._overrides: Optional[TrafficOverrides] = overrides
        self.api_base: str = (
            api_base
            or getattr(config, "WEATHER_API_BASE", "")
            or DEFAULT_WEATHER_API_BASE
        ).rstrip("/")
        # (lat_round, lon_round) -> (monotonic_ts, 'clear' | 'rain')
        self._cache: Dict[Tuple[float, float], Tuple[float, str]] = {}

    @staticmethod
    def _key(lat: float, lon: float) -> Tuple[float, float]:
        return (round(float(lat), 3), round(float(lon), 3))

    def set_overrides(self, overrides: Optional[TrafficOverrides]) -> None:
        """Attach the shared override store (used by the service container)."""
        self._overrides = overrides

    def get_weather(
        self, lat: float, lon: float, force_refresh: bool = False
    ) -> str:
        """Return ``'clear' | 'rain' | 'unknown'`` for the given point."""
        # 1. Manual "it is raining here" trigger wins over everything.
        if self._overrides is not None and self._overrides.get_rain(lat, lon):
            return "rain"

        key = self._key(lat, lon)
        now = time.monotonic()

        # 2. Cache lookup (unless a forced refresh was requested).
        if not force_refresh:
            cached = self._cache.get(key)
            if cached is not None:
                cached_at, status = cached
                if now - cached_at < self.cache_ttl_sec:
                    return status
                self._cache.pop(key, None)

        # 3. Open-Meteo query.
        try:
            payload = self._fetch_open_meteo(float(lat), float(lon))
            status = self._interpret_payload(payload)
        except Exception as exc:  # network, timeout, bad JSON, bad shape
            logger.warning(
                "WeatherService: failed to fetch weather for (%.4f, %.4f): %s; "
                "returning 'unknown'",
                float(lat),
                float(lon),
                exc,
            )
            return "unknown"

        self._cache[key] = (now, status)
        return status

    # ------------------------------------------------------------------
    # Open-Meteo access and parsing
    # ------------------------------------------------------------------

    def _build_url(self, lat: float, lon: float) -> str:
        query = urllib.parse.urlencode(
            {
                "latitude": f"{lat:.5f}",
                "longitude": f"{lon:.5f}",
                "hourly": "precipitation_probability,temperature_2m",
                "forecast_days": "1",
                "timezone": "auto",
                "wind_speed_unit": "ms",
            }
        )
        return f"{self.api_base}?{query}"

    def _fetch_open_meteo(self, lat: float, lon: float) -> Dict[str, Any]:
        """Perform the HTTP request and return the decoded JSON payload."""
        url = self._build_url(lat, lon)
        request = urllib.request.Request(
            url, headers={"User-Agent": "volga-trip-planner/1.0"}
        )
        with urllib.request.urlopen(request, timeout=self.timeout_sec) as response:
            raw = response.read().decode("utf-8")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("Open-Meteo response is not a JSON object")
        return payload

    def _select_upcoming_probabilities(
        self, probabilities: List[Any], times: List[Any]
    ) -> List[float]:
        """Pick precipitation probabilities for the current and next ~2 hours."""
        numeric = [
            float(value) if value is not None else 0.0 for value in probabilities
        ]
        if not numeric:
            return []

        parsed_times: List[Optional[datetime]] = []
        for raw_time in times or []:
            try:
                parsed_times.append(datetime.fromisoformat(str(raw_time)))
            except (TypeError, ValueError):
                parsed_times.append(None)

        if len(parsed_times) == len(numeric) and all(
            item is not None for item in parsed_times
        ):
            valid_times = [item for item in parsed_times if item is not None]
            first = valid_times[0]
            if first.tzinfo is not None:
                now = datetime.now(tz=first.tzinfo)
            else:
                now = datetime.now()
            window_start = now.replace(minute=0, second=0, microsecond=0)
            window_end = window_start + timedelta(hours=2)
            selected = [
                value
                for value, moment in zip(numeric, valid_times)
                if window_start <= moment <= window_end
            ]
            if selected:
                return selected
            # If the provided schedule is stale (e.g. a fixed test fixture),
            # fall back to the first hours of the available forecast.
            future = [
                value for value, moment in zip(numeric, valid_times) if moment >= now
            ]
            if future:
                return future[:3]
        return numeric[:3]

    def _interpret_payload(self, payload: Dict[str, Any]) -> str:
        hourly = payload.get("hourly")
        if not isinstance(hourly, dict):
            raise ValueError("Open-Meteo payload has no 'hourly' block")
        probabilities = hourly.get("precipitation_probability")
        if not isinstance(probabilities, list) or not probabilities:
            raise ValueError(
                "Open-Meteo payload has no 'precipitation_probability' values"
            )
        times = hourly.get("time")
        if not isinstance(times, list):
            times = []
        upcoming = self._select_upcoming_probabilities(probabilities, times)
        if not upcoming:
            raise ValueError("No precipitation probabilities for the next hours")
        max_probability = max(upcoming)
        if max_probability >= self.rain_threshold * 100.0:
            return "rain"
        return "clear"

    def clear_cache(self) -> None:
        """Drop all cached weather responses."""
        self._cache.clear()


__all__ = ["WeatherService"]
