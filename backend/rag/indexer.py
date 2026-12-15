"""Build the FAISS index from offline sources (never imports the notebook)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, List, Optional

import config
from rag.data_processor import DataProcessor

logger = logging.getLogger(__name__)


def build_faiss_index(
    qa_csv: Path = config.QA_CSV,
    pdf_dir: Path = config.RAW_PDFS_DIR,
    txt_dir: Path = config.RAW_TXT_DIR,
    index_path: Path = config.FAISS_INDEX_PATH,
    processed_path: Path = config.PROCESSED_DOCUMENTS_PATH,
    stats_path: Path = config.PROCESSING_STATS_PATH,
    embedding_model: str = config.EMBEDDING_MODEL,
) -> Optional[Any]:
    """Process all sources, save chunks/statistics and build the FAISS index."""
    processor = DataProcessor(embedding_model=embedding_model)
    documents: List[Any] = []

    if qa_csv.exists():
        documents.extend(processor.process_csv_data(qa_csv))
    else:
        logger.warning("QA CSV not found: %s", qa_csv)

    documents.extend(processor.process_pdf_files(pdf_dir))
    documents.extend(processor.process_txt_files(txt_dir))

    if not documents:
        logger.error("No source documents were found; FAISS index not built")
        return None

    chunks = processor.chunk_documents(documents)
    if not chunks:
        logger.error("No chunks were produced; FAISS index not built")
        return None

    processor.save_processed_documents(chunks, processed_path, stats_path)
    return processor.create_faiss_index(chunks, index_path)
