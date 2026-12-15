"""Read-side business logic for attractions, routes, civilizations and regions."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.interfaces import DomainError
from repositories.attractions_repo import AttractionsRepository
from repositories.civilizations_repo import CivilizationsRepository
from repositories.regions_repo import RegionsRepository
from repositories.routes_repo import RoutesRepository


class ContentService:
    def __init__(
        self,
        attractions: AttractionsRepository,
        routes: RoutesRepository,
        civilizations: CivilizationsRepository,
        regions: RegionsRepository,
    ) -> None:
        self.attractions_repo = attractions
        self.routes_repo = routes
        self.civilizations_repo = civilizations
        self.regions_repo = regions

    def list_attractions(
        self, region: Optional[str] = None,
        category: Optional[str] = None,
        price: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        items = self.attractions_repo.all()
        if region:
            items = [item for item in items if item.region == region]
        if category:
            items = [item for item in items if item.category == category]
        if price and price != "any":
            items = [item for item in items if item.price == price]
        return [item.to_dict() for item in items]

    def get_attraction(self, attraction_id: str) -> Dict[str, Any]:
        item = self.attractions_repo.find_by_id(attraction_id)
        if item is None:
            raise DomainError("Attraction not found", 404)
        return item.to_dict()

    def list_routes(
        self, region: Optional[str] = None, route_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        items = self.routes_repo.all()
        if region:
            items = [item for item in items if item.region == region]
        if route_type:
            wanted = route_type.strip().lower()
            items = [item for item in items if item.type.strip().lower() == wanted]
        return [item.to_dict() for item in items]

    def get_route(self, route_id: str) -> Dict[str, Any]:
        item = self.routes_repo.find_by_id(route_id)
        if item is None:
            raise DomainError("Route not found", 404)
        return item.to_dict()

    def list_civilizations(self) -> List[Dict[str, Any]]:
        return [item.to_dict() for item in self.civilizations_repo.all()]

    def get_civilization(self, civilization_id: str) -> Dict[str, Any]:
        item = self.civilizations_repo.find_by_id(civilization_id)
        if item is None:
            raise DomainError("Civilization not found", 404)
        return item.to_dict()

    def get_region(self, region_id: str) -> Dict[str, Any]:
        try:
            detail = self.regions_repo.find_by_id(region_id)
        except FileNotFoundError as exc:
            raise DomainError("regions_detail.csv not found", 404) from exc
        except Exception as exc:
            raise DomainError(str(exc), 500) from exc
        if detail is None:
            raise DomainError("Region not found", 404)
        return detail.to_dict()
