"""CLI wrapper for building the FAISS index from offline sources."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional, Sequence

import config
from rag.indexer import build_faiss_index
from utils.logging import configure_logging

logger = logging.getLogger(__name__)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Volga RAG FAISS index")
    parser.add_argument("--qa-csv", type=Path, default=config.QA_CSV)
    parser.add_argument("--pdf-dir", type=Path, default=config.RAW_PDFS_DIR)
    parser.add_argument("--txt-dir", type=Path, default=config.RAW_TXT_DIR)
    parser.add_argument("--index-path", type=Path, default=config.FAISS_INDEX_PATH)
    parser.add_argument(
        "--processed-path", type=Path, default=config.PROCESSED_DOCUMENTS_PATH
    )
    parser.add_argument("--stats-path", type=Path, default=config.PROCESSING_STATS_PATH)
    parser.add_argument("--embedding-model", default=config.EMBEDDING_MODEL)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    configure_logging(config.LOG_LEVEL)
    args = parse_args(argv)
    store = build_faiss_index(
        qa_csv=args.qa_csv,
        pdf_dir=args.pdf_dir,
        txt_dir=args.txt_dir,
        index_path=args.index_path,
        processed_path=args.processed_path,
        stats_path=args.stats_path,
        embedding_model=args.embedding_model,
    )
    if store is None:
        logger.error("FAISS index build failed")
        return 1
    logger.info("FAISS index ready at %s", args.index_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
