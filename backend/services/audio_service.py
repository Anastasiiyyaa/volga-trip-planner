"""Audio guide generation, writing files into the static audio directory."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import config

logger = logging.getLogger(__name__)


class AudioService:
    def __init__(self, audio_dir: Path = config.AUDIO_DIR) -> None:
        self.audio_dir = audio_dir

    def generate(self, text: str, lang: str) -> Optional[str]:
        """Return the generated filename, or ``None`` on failure."""
        if not text:
            return None
        filename = f"audio_{hash(text)}_{lang}.mp3"
        filepath = self.audio_dir / filename
        try:
            if filepath.exists():
                return filename
            from gtts import gTTS

            gTTS(text=text, lang=lang, slow=False).save(str(filepath))
            return filename
        except Exception as exc:
            logger.error("Audio generation failed: %s", exc)
            return None
