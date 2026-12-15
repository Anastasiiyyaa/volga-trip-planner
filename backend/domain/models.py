"""Typed domain entities matching the CSV schemas of the reference backend."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any, Dict, List, Mapping, Optional


def _text(value: Any) -> str:
    """Normalise a CSV value to a string."""
    return "" if value is None else str(value)


@dataclass(frozen=True)
class Attraction:
    id: str = ""
    name: str = ""
    description: str = ""
    coordinates: str = ""
    photo: str = ""
    video: str = ""
    audio_guide: str = ""
    visit_mode: str = ""
    working_hours: str = ""
    contacts: str = ""
    price: str = ""
    price_text: str = ""
    era: str = ""
    region: str = ""
    category: str = ""

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Attraction":
        return cls(**{item.name: _text(row.get(item.name)) for item in fields(cls)})

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Route:
    id: str = ""
    name: str = ""
    type: str = ""
    duration: str = ""
    duration_text: str = ""
    description: str = ""
    distance: str = ""
    difficulty: str = ""
    transport: str = ""
    points: str = ""
    region: str = ""
    attraction_ids: str = ""
    photo: str = ""
    audio_guide: str = ""

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Route":
        return cls(**{item.name: _text(row.get(item.name)) for item in fields(cls)})

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Civilization:
    id: str = ""
    name: str = ""
    period: str = ""
    description: str = ""
    territory: str = ""
    key_sites: str = ""
    sources: str = ""
    literature: str = ""
    photo: str = ""

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Civilization":
        return cls(**{item.name: _text(row.get(item.name)) for item in fields(cls)})

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RegionDetail:
    description: str = ""
    video: str = ""
    gallery: List[str] = field(default_factory=list)
    capital: str = ""
    population: str = ""
    geography: str = ""
    climate: str = ""
    history: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Comment:
    id: int = 0
    type: str = ""
    target_id: str = ""
    author: str = ""
    text: str = ""
    photo: Optional[str] = None
    timestamp: str = ""

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Comment":
        try:
            comment_id = int(row.get("id", 0))
        except (TypeError, ValueError):
            comment_id = 0
        return cls(
            id=comment_id,
            type=_text(row.get("type")),
            target_id=_text(row.get("target_id")),
            author=_text(row.get("author")),
            text=_text(row.get("text")),
            photo=_text(row.get("photo")) or None,
            timestamp=_text(row.get("timestamp")),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Rating:
    timestamp: str = ""
    question: str = ""
    answer: str = ""
    relevance: str = ""
    accuracy: str = ""
    completeness: str = ""
    clarity: str = ""
    usefulness: str = ""
    user_id: str = "anonymous"
