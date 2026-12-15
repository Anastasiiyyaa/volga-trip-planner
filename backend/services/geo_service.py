"""Geographic calculations and nearby-attraction selection."""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Sequence, Tuple

logger = logging.getLogger(__name__)


class GeoService:
    @staticmethod
    def haversine(
        lat1: float, lon1: float, lat2: float, lon2: float
    ) -> float:
        """Great-circle distance in kilometres."""
        radius = 6371.0
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        d_phi = math.radians(lat2 - lat1)
        d_lambda = math.radians(lon2 - lon1)
        a = (
            math.sin(d_phi / 2) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
        )
        return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def nearby(
        self,
        attractions: Sequence[Any],
        lat: float,
        lon: float,
        limit: int = 10,
        max_distance_km: float = 50.0,
    ) -> List[Dict[str, Any]]:
        """Return up to ``limit`` attractions within ``max_distance_km``."""
        matches: List[Tuple[float, Dict[str, Any]]] = []
        for attraction in attractions:
            item: Dict[str, Any] = (
                attraction.to_dict()
                if hasattr(attraction, "to_dict")
                else dict(attraction)
            )
            coordinates = str(item.get("coordinates", ""))
            if not coordinates:
                continue
            try:
                parts = coordinates.split(",")
                attraction_lat, attraction_lon = float(parts[0]), float(parts[1])
                distance = self.haversine(
                    lat, lon, attraction_lat, attraction_lon
                )
            except (ValueError, TypeError, IndexError) as exc:
                logger.error("Failed to process coordinates %r: %s", coordinates, exc)
                continue
            if distance <= max_distance_km:
                item["distance"] = round(distance, 1)
                matches.append((distance, item))

        matches.sort(key=lambda pair: pair[0])
        return [item for _, item in matches[:limit]]
