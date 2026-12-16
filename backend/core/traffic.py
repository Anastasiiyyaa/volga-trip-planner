"""Time-dependent traffic model for the algorithmic core.

Traffic is modelled as a multiplier applied to the base OSRM duration; the
physical distance does not change. Time-dependent speed profiles and Traffic
Analysis Zones are a standard approach in Time-Dependent VRP (TDVRP) and
road-congestion studies; empirical peak multipliers of 1.5-2x are a common
estimate (see Kok et al., 2012; Franceschetti et al., 2017). Zone coefficients
below are a local heuristic and should be refined with field experiments.
"""

from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .graph import TravelGraph, haversine_km

# Empirical Kazan constants: from local specifics; move to config in production.
KAZAN_CENTER_LAT = 55.7963
KAZAN_CENTER_LON = 49.1088
CENTER_RADIUS_KM = 7.0
RESIDENTIAL_RADIUS_KM = 15.0
HIGHWAY_MAX_RADIUS_KM = 45.0
HIGHWAY_CORRIDOR_HALF_ANGLE_DEG = 10.0
# Approximate radial bearings of the main outbound highways from Kazan centre.
HIGHWAY_BEARINGS_DEG: Tuple[float, ...] = (35.0, 125.0, 215.0, 305.0)

ZONE_FACTORS: Dict[str, float] = {
    "center": 1.3,
    "residential": 1.1,
    "highway": 1.2,
    "suburb": 1.0,
    "default": 1.0,
}


@dataclass(frozen=True)
class TrafficZone:
    """A city traffic zone: centre coordinates and empirical radii in km."""

    name: str
    center_lat: float = KAZAN_CENTER_LAT
    center_lon: float = KAZAN_CENTER_LON
    center_radius_km: float = CENTER_RADIUS_KM
    residential_radius_km: float = RESIDENTIAL_RADIUS_KM
    highway_max_radius_km: float = HIGHWAY_MAX_RADIUS_KM
    highway_corridor_half_angle_deg: float = HIGHWAY_CORRIDOR_HALF_ANGLE_DEG
    highway_bearings_deg: Tuple[float, ...] = HIGHWAY_BEARINGS_DEG


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing from point 1 to point 2 in degrees [0, 360)."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_lambda = math.radians(lon2 - lon1)
    x = math.sin(delta_lambda) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(
        delta_lambda
    )
    return math.degrees(math.atan2(x, y)) % 360.0


class TrafficModel:
    """Zone- and hour-dependent multiplier for OSRM travel durations."""

    def __init__(
        self,
        zones: Optional[List[TrafficZone]] = None,
        weekend_factor: float = 0.9,
    ) -> None:
        self.zones: List[TrafficZone] = list(zones) if zones else [TrafficZone(name="kazan")]
        self.weekend_factor: float = max(float(weekend_factor), 0.0)

    def zone_for(self, lat: float, lon: float) -> str:
        """Return ``'center' | 'residential' | 'highway' | 'suburb' | 'default'``."""
        if not self.zones:
            return "default"
        lat_f = float(lat)
        lon_f = float(lon)
        best_zone = min(
            self.zones,
            key=lambda zone: haversine_km(
                zone.center_lat, zone.center_lon, lat_f, lon_f
            ),
        )
        distance = haversine_km(
            best_zone.center_lat, best_zone.center_lon, lat_f, lon_f
        )
        if distance <= best_zone.center_radius_km:
            return "center"
        if distance <= best_zone.residential_radius_km:
            return "residential"
        if distance <= best_zone.highway_max_radius_km:
            bearing = _bearing_deg(
                best_zone.center_lat, best_zone.center_lon, lat_f, lon_f
            )
            for highway_bearing in best_zone.highway_bearings_deg:
                diff = abs((bearing - highway_bearing + 180.0) % 360.0 - 180.0)
                if diff <= best_zone.highway_corridor_half_angle_deg:
                    return "highway"
        return "suburb"

    def hour_factor(self, hour: int, weekday: int) -> float:
        """Multiplier by hour and weekday (0=Mon .. 6=Sun)."""
        hour_int = int(hour) % 24
        weekday_int = int(weekday) % 7
        if weekday_int >= 5:
            if 9 <= hour_int <= 12:
                base = 1.2
            elif 13 <= hour_int <= 18:
                base = 1.1
            else:
                base = 0.9
            return base * self.weekend_factor
        if 7 <= hour_int <= 9:
            return 1.8  # morning peak
        if 10 <= hour_int <= 16:
            return 1.1  # inter-peak
        if 17 <= hour_int <= 19:
            return 1.9  # evening peak (17:00-19:29)
        if 20 <= hour_int <= 21:
            return 1.0  # late evening (19:30-21:59)
        return 0.8  # night (22:00-06:59)

    def zone_factor(self, zone: str) -> float:
        """Zone multiplier: centre 1.3, residential 1.1, highway 1.2, others 1.0."""
        return ZONE_FACTORS.get(zone, ZONE_FACTORS["default"])

    def duration_multiplier(
        self,
        lat_from: float,
        lon_from: float,
        lat_to: float,
        lon_to: float,
        hour: int,
        weekday: int,
    ) -> float:
        """Multiplier for an edge: ``hour_factor * max(zone_factor(from), zone_factor(to))``."""
        hour_mult = self.hour_factor(hour, weekday)
        zone_from = self.zone_factor(self.zone_for(lat_from, lon_from))
        zone_to = self.zone_factor(self.zone_for(lat_to, lon_to))
        return hour_mult * max(zone_from, zone_to)


class TrafficOverrides:
    """In-memory store of manual "traffic here" / "it is raining" triggers.

    Entries live in process memory only (enough for the MVP; move to Redis or
    a DB table in production). Coordinates are rounded to 3 decimal places
    (~100 m) to form the lookup key. Rain and traffic triggers are stored
    independently, so both can be active at the same point.
    """

    def __init__(self, default_ttl_min: int = 60) -> None:
        self.default_ttl_min: int = max(int(default_ttl_min), 0)
        # (kind, lat_round, lon_round) -> {'kind', 'factor', 'expires_at'}
        # expires_at is a time.monotonic() timestamp.
        self._items: Dict[Tuple[str, float, float], Dict[str, Any]] = {}

    @staticmethod
    def _key(lat: float, lon: float) -> Tuple[float, float]:
        return (round(float(lat), 3), round(float(lon), 3))

    def _ttl_seconds(self, ttl_min: Optional[int]) -> float:
        ttl = self.default_ttl_min if ttl_min is None else max(int(ttl_min), 0)
        return float(ttl) * 60.0

    def set_rain(
        self, lat: float, lon: float, ttl_min: Optional[int] = None
    ) -> None:
        lat_r, lon_r = self._key(lat, lon)
        self._items[("rain", lat_r, lon_r)] = {
            "kind": "rain",
            "factor": None,
            "expires_at": time.monotonic() + self._ttl_seconds(ttl_min),
        }

    def set_traffic(
        self,
        lat: float,
        lon: float,
        factor: float = 2.0,
        ttl_min: Optional[int] = None,
    ) -> None:
        lat_r, lon_r = self._key(lat, lon)
        self._items[("traffic", lat_r, lon_r)] = {
            "kind": "traffic",
            "factor": float(factor),
            "expires_at": time.monotonic() + self._ttl_seconds(ttl_min),
        }

    def get_rain(self, lat: float, lon: float) -> bool:
        self.sweep()
        lat_r, lon_r = self._key(lat, lon)
        return ("rain", lat_r, lon_r) in self._items

    def get_traffic(self, lat: float, lon: float) -> Optional[float]:
        self.sweep()
        lat_r, lon_r = self._key(lat, lon)
        item = self._items.get(("traffic", lat_r, lon_r))
        if item is None:
            return None
        return float(item["factor"])

    def sweep(self) -> None:
        """Remove expired entries (called on every access)."""
        now = time.monotonic()
        expired = [
            key for key, item in self._items.items() if item["expires_at"] <= now
        ]
        for key in expired:
            self._items.pop(key, None)

    def snapshot(self) -> Dict[str, List[List[float]]]:
        """Return active overrides for ``GET /api/route/overrides``."""
        self.sweep()
        rain_points: List[List[float]] = []
        traffic_points: List[List[float]] = []
        for (kind, lat_r, lon_r), item in sorted(self._items.items()):
            if kind == "rain":
                rain_points.append([lat_r, lon_r])
            elif kind == "traffic":
                traffic_points.append([lat_r, lon_r, float(item["factor"])])
        return {
            "rain_points": rain_points,
            "traffic_points": traffic_points,
        }

    def clear(self) -> None:
        """Drop all overrides (handy for tests and local debugging)."""
        self._items.clear()


def apply_traffic(
    graph: TravelGraph,
    traffic: TrafficModel,
    overrides: Optional[TrafficOverrides],
    start_minute: int,
    start_weekday: int,
) -> TravelGraph:
    """Return a new ``TravelGraph`` with traffic-adjusted durations.

    ``distance`` is a physical road length and never changes. Every edge
    duration becomes ``base_duration * multiplier`` where the multiplier is
    ``max(traffic.duration_multiplier(...), overrides at from, overrides at to)``.
    The same hour ``(start_minute // 60) % 24`` is used for every edge: in this
    MVP we do not accumulate travel time along the route, which is sufficient
    for a static pre-trip estimate (a time-dependent variant could advance the
    clock per edge).

    The input graph is never mutated: the matrices are copied.
    """
    hour = (int(start_minute) // 60) % 24
    weekday = int(start_weekday) % 7

    result = copy.copy(graph)
    n = graph.n
    distance = [list(row) for row in graph.distance_matrix]
    duration = [list(row) for row in graph.duration_matrix]

    coordinates: List[Tuple[float, float]] = []
    for index in range(n):
        if graph.start_index is not None and index == graph.start_index:
            start_lat, start_lon = graph.start_point or (0.0, 0.0)
            coordinates.append((float(start_lat), float(start_lon)))
        else:
            attraction = graph.attractions[index]
            coordinates.append((float(attraction.lat), float(attraction.lon)))

    override_factors: List[Optional[float]] = []
    for lat, lon in coordinates:
        override_factors.append(
            overrides.get_traffic(lat, lon) if overrides is not None else None
        )

    for i in range(n):
        lat_from, lon_from = coordinates[i]
        for j in range(n):
            if i == j:
                continue
            base = duration[i][j]
            if base == 0.0:
                continue
            lat_to, lon_to = coordinates[j]
            factor = traffic.duration_multiplier(
                lat_from, lon_from, lat_to, lon_to, hour, weekday
            )
            override_from = override_factors[i]
            override_to = override_factors[j]
            if override_from is not None and override_from > factor:
                factor = override_from
            if override_to is not None and override_to > factor:
                factor = override_to
            duration[i][j] = base * factor

    result.distance_matrix = distance
    result.duration_matrix = duration
    return result
