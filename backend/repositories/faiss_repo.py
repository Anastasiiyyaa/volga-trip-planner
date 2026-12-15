"""Lazy FAISS vector store loader (heavy ML imports happen on first use)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


class FaissRepository:
    """Load a local FAISS index with lazily-created embeddings."""

    def load(self, index_path: Path, embedding_model: str) -> Optional[Any]:
        try:
            from langchain_community.vectorstores import FAISS
            from langchain_huggingface import HuggingFaceEmbeddings

            embeddings = HuggingFaceEmbeddings(model_name=embedding_model)
            vector_store = FAISS.load_local(
                str(index_path),
                embeddings,
                allow_dangerous_deserialization=True,
            )
            logger.info("Loaded FAISS index from %s", index_path)
            return vector_store
        except Exception as exc:
            logger.exception("Failed to load FAISS index %s: %s", index_path, exc)
            return None
