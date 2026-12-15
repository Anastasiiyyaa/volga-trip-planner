"""Generic typed CSV access with the reference backend's parsing rules."""

from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

logger = logging.getLogger(__name__)


class CsvRepository:
    """Read and append UTF-8 CSV rows without any Flask dependencies."""

    def read_rows(
        self,
        path: Path,
        require_id: bool = True,
        missing_ok: bool = True,
    ) -> List[Dict[str, Any]]:
        """Return cleaned rows; optionally skip rows without an ``id`` field."""
        rows: List[Dict[str, Any]] = []
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle, skipinitialspace=True)
                for row in reader:
                    if require_id and not row.get("id"):
                        continue
                    clean_row: Dict[str, Any] = {}
                    for key, value in row.items():
                        if key is None or not str(key).strip():
                            continue
                        clean_row[str(key).strip()] = (
                            value.strip() if isinstance(value, str) else value
                        )
                    rows.append(clean_row)
        except FileNotFoundError:
            if not missing_ok:
                raise
            logger.warning("CSV file not found: %s", path)
        except (OSError, csv.Error) as exc:
            if not missing_ok:
                raise
            logger.error("Failed to read CSV %s: %s", path, exc)
        return rows

    def append_row(
        self, path: Path, values: Sequence[Any], headers: Sequence[str]
    ) -> None:
        """Append a row, writing the header first for a new/empty file."""
        needs_header = not path.exists() or path.stat().st_size == 0
        try:
            with path.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                if needs_header:
                    writer.writerow(list(headers))
                writer.writerow(list(values))
        except OSError as exc:
            logger.error("Failed to append to CSV %s: %s", path, exc)
            raise

    @staticmethod
    def as_mapping(row: Mapping[str, Any]) -> Mapping[str, Any]:
        """Return a read-only view of a row for typed entity constructors."""
        return row
