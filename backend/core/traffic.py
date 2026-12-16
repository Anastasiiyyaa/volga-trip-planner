"""Time-dependent traffic model for the algorithmic core.

Traffic is modelled as a multiplier applied to the base OSRM duration; the
physical distance does not change. Time-dependent speed profiles and Traffic
Analysis Zones are a standard approach in Time-Dependent VRP (TDVRP) and
road-congestion studies; empirical peak multipliers of 1.5-2x are a common
estimate (see Kok et al., 2012; Franceschetti et al., 2017). Zone coefficients
below are a local heuristic and should be refined with field experiments.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .graph import haversine_km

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
