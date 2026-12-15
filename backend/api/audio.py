"""Text-to-speech endpoint."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify

from api import get_services, json_body

bp = Blueprint("audio_api", __name__, url_prefix="/api")


@bp.post("/audio")
def create_audio() -> Any:
    data = json_body()
    text = data.get("text")
    if not text:
        return jsonify({"error": "Text required"}), 400
    filename = get_services().audio.generate(str(text), str(data.get("lang", "ru")))
    if not filename:
        return jsonify({"error": "Audio generation failed"}), 500
    return jsonify({"audio_url": f"/audio/{filename}"})
