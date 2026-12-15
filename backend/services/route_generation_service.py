"""Generation of themed routes from attraction categories."""

from __future__ import annotations

from typing import Any, Dict, List

from domain.interfaces import DomainError
from domain.route_types import CATEGORY_MAP, DURATION_NAMES, TYPE_NAMES
from services.content_service import ContentService


class RouteGenerationService:
    def __init__(self, content: ContentService) -> None:
        self.content = content

    def generate(
        self, region: str, route_type: str, duration: str
    ) -> Dict[str, Any]:
        """Build a route payload or raise ``DomainError`` when impossible."""
        region_attractions = [
            item for item in self.content.list_attractions(region=region)
            if item.get("region") == region
        ]
        allowed_categories = CATEGORY_MAP.get(route_type, [])
        filtered = [
            item for item in region_attractions
            if item.get("category") in allowed_categories
        ]
        if len(filtered) < 3:
            filtered = region_attractions[:5]
        points: List[Dict[str, Any]] = filtered[:5]
        if not points:
            raise DomainError("Cannot generate route", 400)

        type_name = TYPE_NAMES.get(route_type, route_type)
        duration_name = DURATION_NAMES.get(duration, duration)
        return {
            "name": f"{type_name} маршрут ({duration_name})",
            "description": (
                f"Маршрут продолжительностью {duration_name} "
                "по достопримечательностям региона."
            ),
            "type": route_type,
            "duration": duration,
            "points": points,
        }
