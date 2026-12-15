"""Comment list and creation endpoints (multipart upload supported)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from flask import Blueprint, jsonify, request

from api import get_services

bp = Blueprint("comments_api", __name__, url_prefix="/api")


@bp.get("/comments")
def get_comments() -> Any:
    target_type = request.args.get("type")
    target_id = request.args.get("id")
    if not target_type or not target_id:
        return jsonify({"error": "Missing type or id"}), 400
    comments = get_services().comments.list_comments(target_type, target_id)
    return jsonify([comment.to_dict() for comment in comments])


@bp.post("/comments")
def add_comment() -> Tuple[Any, int]:
    target_type = request.form.get("type")
    target_id = request.form.get("target_id")
    author = str(request.form.get("author", "Аноним")).strip()
    text = str(request.form.get("text", "")).strip()
    if not target_type or not target_id or not text:
        return jsonify({"error": "Missing required fields"}), 400

    photo = request.files.get("photo")
    photo_name: Optional[str] = photo.filename if photo and photo.filename else None
    photo_bytes: Optional[bytes] = photo.read() if photo_name and photo else None

    comment = get_services().comments.add_comment(
        target_type, target_id, author, text, photo_name, photo_bytes
    )
    return jsonify(comment.to_dict()), 201
