"""Answer rating submission."""

from __future__ import annotations

from datetime import datetime
from typing import Mapping

from domain.models import Rating
from repositories.ratings_repo import RatingsRepository

RATING_FIELDS = (
    "question",
    "answer",
    "relevance",
    "accuracy",
    "completeness",
    "clarity",
    "usefulness",
)


class RatingsService:
    def __init__(self, repository: RatingsRepository) -> None:
        self.repository = repository

    def submit(self, data: Mapping[str, object]) -> None:
        """Persist a rating with an ISO timestamp and anonymous default user."""
        rating = Rating(
            timestamp=datetime.now().isoformat(),
            **{field: str(data.get(field, "")) for field in RATING_FIELDS},
            user_id=str(data.get("user_id", "anonymous")),
        )
        self.repository.append(rating)
