"""Logging configuration shared by the backend entry point and scripts."""

from __future__ import annotations

import logging
from typing import Optional

LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def configure_logging(level_name: str = "INFO") -> logging.Logger:
    """Configure root logging once and return the application logger."""
    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(level=level, format=LOG_FORMAT)
    application_logger = logging.getLogger("volga_trip_planner")
    application_logger.setLevel(level)
    return application_logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Return a named logger under the application namespace."""
    suffix = f".{name}" if name else ""
    return logging.getLogger(f"volga_trip_planner{suffix}")
