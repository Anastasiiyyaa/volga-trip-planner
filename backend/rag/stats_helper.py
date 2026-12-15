"""Statistics extracted from processed chunks (moved out of the notebook)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Sequence

logger = logging.getLogger(__name__)


def calculate_statistics(chunks: Sequence[Any]) -> Dict[str, Any]:
    """Count chunks per source, document type and chunking method."""
    stats: Dict[str, Any] = {
        "total_chunks": len(chunks),
        "sources": {},
        "types": {},
        "methods": {},
    }
    for chunk in chunks:
        source = str(chunk.metadata.get("source", "unknown"))
        doc_type = str(chunk.metadata.get("type", "unknown"))
        method = str(chunk.metadata.get("method", "direct"))
        for key, value in (
            ("sources", source),
            ("types", doc_type),
            ("methods", method),
        ):
            counts: Dict[str, int] = stats[key]
            counts[value] = counts.get(value, 0) + 1
    return stats


def save_statistics(stats: Dict[str, Any], path: Path) -> None:
    """Persist statistics as UTF-8 JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(stats, handle, ensure_ascii=False, indent=2)
    logger.info("Saved processing statistics to %s", path)
