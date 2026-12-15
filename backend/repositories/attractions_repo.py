"""Attraction repository backed by attractions.csv."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import config
from domain.models import Attraction
from repositories.csv_repository import CsvRepository


class AttractionsRepository(CsvRepository):
    def __init__(self, path: Path = config.ATTRACTIONS_CSV) -> None:
        self.path = path

    def all(self) -> List[Attraction]:
        return [Attraction.from_row(row) for row in self.read_rows(self.path)]

    def find_by_id(self, attraction_id: str) -> Optional[Attraction]:
        for attraction in self.all():
            if attraction.id == attraction_id:
                return attraction
        return None
