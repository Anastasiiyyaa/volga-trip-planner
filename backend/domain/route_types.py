"""Route vocabularies. Adding a type here requires no changes to the service."""

from __future__ import annotations

from typing import Dict, List

TYPE_NAMES: Dict[str, str] = {
    "archaeology": "Археологический",
    "religion": "Религиозный",
    "ethno": "Этнографический",
    "family": "Семейный",
    "walking": "Пешеходный",
    "cycling": "Велосипедный",
}

DURATION_NAMES: Dict[str, str] = {
    "half_day": "полдня",
    "one_day": "1 день",
    "two_three_days": "2-3 дня",
    "week": "неделя",
}

CATEGORY_MAP: Dict[str, List[str]] = {
    "archaeology": ["ancient_sites", "kurgans", "fortresses", "museums"],
    "religion": ["churches", "holy_places"],
    "ethno": ["ethno_centers", "museums"],
    "family": ["ancient_sites", "fortresses", "churches", "museums"],
    "walking": ["ancient_sites", "kurgans", "fortresses"],
    "cycling": ["ancient_sites", "kurgans", "fortresses", "churches"],
}
