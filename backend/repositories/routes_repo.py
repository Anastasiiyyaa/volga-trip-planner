"""Route repository backed by routes.csv."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import config
from domain.models import Route
from repositories.csv_repository import CsvRepository


class RoutesRepository(CsvRepository):
    def __init__(self, path: Path = config.ROUTES_CSV) -> None:
        self.path = path

    def all(self) -> List[Route]:
        return [Route.from_row(row) for row in self.read_rows(self.path)]

    def find_by_id(self, route_id: str) -> Optional[Route]:
        for route in self.all():
            if route.id == route_id:
                return route
        return None
