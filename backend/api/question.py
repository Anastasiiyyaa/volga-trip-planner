"""RAG question endpoint with the reference async loop handling."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from flask import Blueprint, jsonify

from api import get_rag, json_body
from utils.decorators import translate_fields

logger = logging.getLogger(__name__)
bp = Blueprint("question_api", __name__, url_prefix="/api")


@bp.post("/question")
@translate_fields("answer")
def ask_question() -> Any:
    data = json_body()
    question = data.get("question")
    if not question:
        return {"error": "Question required"}, 400

    rag = get_rag()
    if rag is None:
        return {"error": "RAG service unavailable"}, 503

    try:
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        answer = loop.run_until_complete(rag.answer(str(question)))
        return {"answer": answer}
    except Exception as exc:
        logger.error("Error answering question: %s", exc)
        return {"error": "Failed to get answer"}, 500


@bp.get("/status")
def get_status() -> Dict[str, Any]:
    return jsonify({"rag_available": get_rag() is not None, "status": "ok"})
