"""Root, uploaded-photo, image and audio file routes."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Blueprint, Response, jsonify, send_from_directory

import config

bp = Blueprint("static_files", __name__)

PLACEHOLDER = (
    "<!doctype html><html lang='ru'><head><meta charset='utf-8'>"
    "<title>Volga Trip Planner</title></head>"
    "<body><h1>Volga Trip Planner backend</h1>"
    "<p>Frontend build is not available in this environment.</p></body></html>"
)


def _is_within(base: Path, candidate: Path) -> bool:
    """Guard against path traversal outside ``base``."""
    try:
        return os.path.commonpath([str(base), str(candidate)]) == str(base)
    except ValueError:
        return False


@bp.get("/")
def index() -> Any:
    """Serve the built SPA, the dev index, or a placeholder."""
    for directory in (config.FRONTEND_DIST_DIR, config.FRONTEND_DEV_DIR):
        index_file = directory / "index.html"
        if index_file.is_file():
            return send_from_directory(str(directory), "index.html")
    return Response(PLACEHOLDER, mimetype="text/html")


@bp.get("/uploads/comments/<filename>")
def serve_comment_photo(filename: str) -> Any:
    return send_from_directory(str(config.UPLOAD_COMMENTS_DIR), filename)


@bp.get("/images/<path:filename>")
def serve_image(filename: str) -> Any:
    base = config.IMAGES_DIR.resolve()
    candidate = (config.IMAGES_DIR / filename).resolve()
    if not _is_within(base, candidate):
        return jsonify({"error": "Forbidden"}), 403
    if candidate.is_file():
        return send_from_directory(str(candidate.parent), candidate.name)
    return jsonify({"error": "Image not found"}), 404


@bp.get("/audio/<path:filename>")
def serve_audio(filename: str) -> Any:
    base = config.AUDIO_DIR.resolve()
    candidate = (config.AUDIO_DIR / filename).resolve()
    if not _is_within(base, candidate) or not candidate.is_file():
        return jsonify({"error": "Audio not found"}), 404
    return send_from_directory(str(candidate.parent), candidate.name)
