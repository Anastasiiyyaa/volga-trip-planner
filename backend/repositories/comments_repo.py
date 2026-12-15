"""Comment repository: next id, type/target filtering and CSV append."""

from __future__ import annotations

from pathlib import Path
from typing import List, Sequence

import config
from domain.models import Comment
from repositories.csv_repository import CsvRepository

COMMENTS_HEADERS: Sequence[str] = (
    "id",
    "type",
    "target_id",
    "author",
    "text",
    "photo",
    "timestamp",
)


class CommentsRepository(CsvRepository):
    def __init__(self, path: Path = config.COMMENTS_CSV) -> None:
        self.path = path

    def next_id(self) -> int:
        max_id = 0
        for row in self.read_rows(self.path):
            try:
                max_id = max(max_id, int(row.get("id", 0)))
            except (TypeError, ValueError):
                continue
        return max_id + 1

    def find(self, target_type: str, target_id: str) -> List[Comment]:
        comments = [
            Comment.from_row(row)
            for row in self.read_rows(self.path)
            if str(row.get("type", "")) == target_type
            and str(row.get("target_id", "")) == target_id
        ]
        comments.sort(key=lambda item: item.id, reverse=True)
        return comments

    def append(self, comment: Comment) -> None:
        self.append_row(
            self.path,
            [
                comment.id,
                comment.type,
                comment.target_id,
                comment.author,
                comment.text,
                comment.photo or "",
                comment.timestamp,
            ],
            COMMENTS_HEADERS,
        )
