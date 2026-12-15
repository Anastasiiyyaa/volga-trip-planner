"""Rating repository: append answer evaluations to ratings.csv."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import config
from domain.models import Rating
from repositories.csv_repository import CsvRepository

RATINGS_HEADERS: Sequence[str] = (
    "timestamp",
    "question",
    "answer",
    "relevance",
    "accuracy",
    "completeness",
    "clarity",
    "usefulness",
    "user_id",
)


class RatingsRepository(CsvRepository):
    def __init__(self, path: Path = config.RATINGS_CSV) -> None:
        self.path = path

    def append(self, rating: Rating) -> None:
        self.append_row(
            self.path,
            [
                rating.timestamp,
                rating.question,
                rating.answer,
                rating.relevance,
                rating.accuracy,
                rating.completeness,
                rating.clarity,
                rating.usefulness,
                rating.user_id,
            ],
            RATINGS_HEADERS,
        )
