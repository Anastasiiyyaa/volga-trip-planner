"""Domain layer: entities, errors, protocols and route vocabularies."""

from __future__ import annotations

from domain.interfaces import DomainError
from domain.models import Attraction, Civilization, Comment, Rating, RegionDetail, Route
from domain.route_types import CATEGORY_MAP, DURATION_NAMES, TYPE_NAMES

__all__ = [
    "CATEGORY_MAP",
    "DURATION_NAMES",
    "TYPE_NAMES",
    "Attraction",
    "Civilization",
    "Comment",
    "DomainError",
    "Rating",
    "RegionDetail",
    "Route",
]
