"""Comment creation (including uploaded photos) and retrieval."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import List, Optional

import config
from domain.models import Comment
from repositories.comments_repo import CommentsRepository

logger = logging.getLogger(__name__)

ALLOWED_PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}


class CommentsService:
    def __init__(
        self,
        repository: CommentsRepository,
        upload_dir: Path = config.UPLOAD_COMMENTS_DIR,
    ) -> None:
        self.repository = repository
        self.upload_dir = upload_dir

    def list_comments(self, target_type: str, target_id: str) -> List[Comment]:
        return self.repository.find(target_type, target_id)

    def add_comment(
        self,
        target_type: str,
        target_id: str,
        author: str,
        text: str,
        photo_name: Optional[str] = None,
        photo_bytes: Optional[bytes] = None,
    ) -> Comment:
        """Save an optional photo and append a new comment row."""
        from datetime import datetime

        photo_filename = self._save_photo(photo_name, photo_bytes)
        comment = Comment(
            id=self.repository.next_id(),
            type=target_type,
            target_id=target_id,
            author=author,
            text=text,
            photo=photo_filename,
            timestamp=datetime.now().isoformat(),
        )
        self.repository.append(comment)
        return comment

    def _save_photo(
        self, photo_name: Optional[str], photo_bytes: Optional[bytes]
    ) -> Optional[str]:
        if not photo_name or photo_bytes is None:
            return None
        extension = Path(photo_name).suffix.lower()
        if extension not in ALLOWED_PHOTO_EXTENSIONS:
            return None
        filename = f"{uuid.uuid4().hex}{extension}"
        try:
            self.upload_dir.mkdir(parents=True, exist_ok=True)
            (self.upload_dir / filename).write_bytes(photo_bytes)
            return filename
        except OSError as exc:
            logger.error("Failed to save comment photo: %s", exc)
            return None
