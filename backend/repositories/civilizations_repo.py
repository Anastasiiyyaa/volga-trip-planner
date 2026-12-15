"""Civilization repository backed by civilizations.csv."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import config
from domain.models import Civilization
from repositories.csv_repository import CsvRepository


class CivilizationsRepository(CsvRepository):
    def __init__(self, path: Path = config.CIVILIZATIONS_CSV) -> None:
        self.path = path

    def all(self) -> List[Civilization]:
        return [Civilization.from_row(row) for row in self.read_rows(self.path)]

    def find_by_id(self, civilization_id: str) -> Optional[Civilization]:
        for civilization in self.all():
            if civilization.id == civilization_id:
                return civilization
        return None
