"""Offline RAG pipeline helpers: data processing, stats, indexing, formatting."""

from __future__ import annotations

from rag.document_formatting import format_docs
from rag.stats_helper import calculate_statistics, save_statistics

__all__ = ["calculate_statistics", "format_docs", "save_statistics"]
