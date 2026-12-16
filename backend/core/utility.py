"""Attraction utility model with Saaty-derived weights (section 1.4.2)."""

from __future__ import annotations

from typing import Dict, List, Optional

from .models import Attraction, UserProfile

# Saaty pairwise-comparison weights; the four values sum to 1.0.
W_INTERESTS = 0.564
W_EXPERT = 0.263
W_POPULARITY = 0.118
W_SEASONALITY = 0.055

# Weather multipliers depending on the attraction type:
# 0 - indoor, 1 - open air, 2 - mixed.
K_WEATHER_RAIN: Dict[int, float] = {0: 1.2, 1: 0.5, 2: 0.85}
K_WEATHER_DEFAULT = 1.0


def weather_coefficient(weather: Optional[str], indoor: int) -> float:
    """Return ``K_weather`` for the given weather and ``indoor`` type."""
    normalized = (weather or "clear").strip().lower()
    if normalized == "rain":
        return K_WEATHER_RAIN.get(int(indoor), K_WEATHER_DEFAULT)
    return K_WEATHER_DEFAULT


class UtilityCalculator:
    """Precomputes base and weather-adjusted utility for every attraction."""

    def __init__(self, attractions: List[Attraction], profile: UserProfile) -> None:
        self.attractions: List[Attraction] = list(attractions)
        self.profile: UserProfile = profile
        self._s_base: List[float] = []
        self._s_effective: List[float] = []
        self._compute()

    def _compute(self) -> None:
        interests = self.profile.interests or {}
        current_season = self.profile.current_season
        if current_season is not None:
            current_season = str(current_season).strip().lower()
        weather = self.profile.weather

        for attraction in self.attractions:
            category = attraction.category
            z_interests = sum(
                float(weight) * (1.0 if category == interest else 0.0)
                for interest, weight in interests.items()
            )
            z_expert = float(attraction.expert_score) / 5.0
            z_popularity = float(attraction.popularity) / 10.0
            if current_season is None:
                z_seasonality = 1.0
            else:
                seasonality = str(attraction.seasonality or "y").strip().lower()
                z_seasonality = 1.0 if seasonality in {"y", current_season} else 0.5

            s_base = (
                W_INTERESTS * z_interests
                + W_EXPERT * z_expert
                + W_POPULARITY * z_popularity
                + W_SEASONALITY * z_seasonality
            )
            k_weather = weather_coefficient(weather, attraction.indoor)
            self._s_base.append(s_base)
            self._s_effective.append(s_base * k_weather)

    def s(self, i: int) -> float:
        """Effective utility ``S_effective[i]`` including the weather factor."""
        return self._s_effective[i]

    def s_base(self, i: int) -> float:
        """Base utility ``S_base[i]`` without the weather factor."""
        return self._s_base[i]

    def all_s(self) -> List[float]:
        """Return a copy of all effective utilities in attraction order."""
        return list(self._s_effective)

    def sum_all_s(self) -> float:
        """Sum of effective utilities used to normalise ``F1``."""
        return sum(self._s_effective)
