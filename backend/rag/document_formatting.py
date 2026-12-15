"""Document formatting used by the RAG prompt (from the old rag_service.py)."""

from __future__ import annotations

import re
from typing import Any, List


def format_docs(docs: List[Any]) -> str:
    """Render retrieved documents as a numbered context block."""
    formatted_context: List[str] = []
    for index, doc in enumerate(docs):
        source = doc.metadata.get("source", "Неизвестный источник")
        source_clean = re.sub(
            r"\.(pdf|txt|csv)$", "", str(source), flags=re.IGNORECASE
        )
        doc_type = doc.metadata.get("type", "Неизвестный тип")
        if doc_type == "qa":
            content = f"Вопрос-Ответ из QA-базы: {doc.page_content.strip()}"
        else:
            content = doc.page_content.strip()
        formatted_context.append(
            f"--- ИСТОЧНИК {index + 1} ({source_clean}) ---\n{content}\n"
        )
    return "\n".join(formatted_context)
