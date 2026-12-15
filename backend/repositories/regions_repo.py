"""Region detail repository backed by regions_detail.csv."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import config
from domain.models import RegionDetail
from repositories.csv_repository import CsvRepository


class RegionsRepository(CsvRepository):
    def __init__(self, path: Path = config.REGIONS_DETAIL_CSV) -> None:
        self.path = path

    def all_rows(self) -> List[Dict[str, Any]]:
        """Read rows without the generic ``id`` filter (this CSV has none)."""
        return self.read_rows(self.path, require_id=False, missing_ok=False)

    def find_by_id(self, region_id: str) -> Optional[RegionDetail]:
        for row in self.all_rows():
            if str(row.get("region", "")).strip() != region_id:
                continue
            photos = str(row.get("photos", "") or "")
            gallery = [item.strip() for item in photos.split(",") if item.strip()]
            return RegionDetail(
                description=str(row.get("description", "") or ""),
                video=str(row.get("video", "") or ""),
                gallery=gallery,
                capital=str(row.get("capital", "") or ""),
                population=str(row.get("population", "") or ""),
                geography=str(row.get("geography", "") or ""),
                climate=str(row.get("climate", "") or ""),
                history=str(row.get("history", "") or ""),
            )
        return None
