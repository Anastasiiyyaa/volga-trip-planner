"""Offline document processing: QA CSV, PDF, TXT, chunking and FAISS IO.

All heavy third-party libraries and the HuggingFace embedding model are
imported/created lazily, so importing this module never downloads a model.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from rag.stats_helper import calculate_statistics, save_statistics

logger = logging.getLogger(__name__)


def _new_document(content: str, metadata: Dict[str, Any]) -> Any:
    from langchain_core.documents import Document

    return Document(page_content=content, metadata=metadata)


class DataProcessor:
    """Prepare documents and build/load a local FAISS index."""

    def __init__(self, embedding_model: str, device: str = "cpu") -> None:
        self.embedding_model = embedding_model
        self.device = device
        self._embeddings: Optional[Any] = None
        self._splitter: Optional[Any] = None

    @property
    def embeddings(self) -> Any:
        """Create embeddings on first use (model download happens here)."""
        if self._embeddings is None:
            from langchain_huggingface import HuggingFaceEmbeddings

            self._embeddings = HuggingFaceEmbeddings(
                model_name=self.embedding_model,
                model_kwargs={"device": self.device},
            )
        return self._embeddings

    def process_csv_data(self, csv_path: Path) -> List[Any]:
        """Turn a QA CSV into LangChain documents."""
        try:
            import pandas as pd

            frame = pd.read_csv(csv_path)
        except Exception as exc:
            logger.error("Error reading CSV %s: %s", csv_path, exc)
            return []

        documents: List[Any] = []
        for _, row in frame.iterrows():
            theme = row.get("Тематика", "")
            region = row.get("Регион", "")
            content = (
                "ЗАГОЛОВОК: Ответы на вопросы по туризму Поволжья\n"
                f"ТЕМАТИКА: {theme}\n"
                f"РЕГИОН: {region}\n"
                f"ВОПРОС: {row.get('Вопрос', '')}\n"
                f"ОТВЕТ: {row.get('Ответ', '')}"
            )
            documents.append(
                _new_document(
                    content.strip(),
                    {
                        "source": "csv_dataset",
                        "theme": theme,
                        "culture": row.get("Культура", ""),
                        "type": "qa",
                    },
                )
            )
        logger.info("Processed %d QA documents from CSV", len(documents))
        return documents

    @staticmethod
    def clean_text(text: str) -> str:
        """Collapse whitespace and strip unsupported punctuation."""
        if not text:
            return ""
        text = re.sub(r"\n+", "\n", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"[^\w\sа-яА-ЯёЁ.,!?;:()\-—«»]", "", text)
        return text.strip()

    def process_pdf_files(self, pdf_folder: Path) -> List[Any]:
        """Extract one document per non-empty PDF page using PyMuPDF."""
        documents: List[Any] = []
        if not pdf_folder.exists():
            logger.warning("PDF folder does not exist: %s", pdf_folder)
            return documents
        try:
            import fitz
        except ImportError as exc:
            logger.error("PyMuPDF is unavailable: %s", exc)
            return documents

        pdf_files = [
            item for item in pdf_folder.iterdir()
            if item.is_file() and item.suffix.lower() == ".pdf"
        ]
        for pdf_path in pdf_files:
            try:
                with fitz.open(str(pdf_path)) as pdf:
                    for page_number in range(len(pdf)):
                        text = pdf.load_page(page_number).get_text()
                        if not text or not text.strip():
                            continue
                        documents.append(
                            _new_document(
                                self.clean_text(text),
                                {
                                    "source": pdf_path.name,
                                    "page": page_number + 1,
                                    "type": "pdf",
                                },
                            )
                        )
            except Exception as exc:
                logger.error("Failed to process PDF %s: %s", pdf_path, exc)
        logger.info("Processed %d PDF page documents", len(documents))
        return documents

    def process_txt_files(self, txt_folder: Path) -> List[Any]:
        """Read plain-text sources, trying common Russian encodings."""
        documents: List[Any] = []
        if not txt_folder.exists():
            logger.warning("TXT folder does not exist: %s", txt_folder)
            return documents

        for txt_path in txt_folder.iterdir():
            if not txt_path.is_file() or txt_path.suffix.lower() != ".txt":
                continue
            text: Optional[str] = None
            for encoding in ("utf-8", "windows-1251", "cp1251", "iso-8859-1"):
                try:
                    text = txt_path.read_text(encoding=encoding)
                    break
                except (UnicodeDecodeError, OSError):
                    continue
            if not text or not text.strip():
                logger.warning("Could not read text from %s", txt_path)
                continue
            documents.append(
                _new_document(
                    self.clean_text(text),
                    {"source": txt_path.name, "type": "txt"},
                )
            )
        logger.info("Processed %d TXT documents", len(documents))
        return documents

    def chunk_documents(self, documents: List[Any]) -> List[Any]:
        """Split documents into overlapping chunks."""
        if not documents:
            return []
        if self._splitter is None:
            from langchain_text_splitters import RecursiveCharacterTextSplitter

            self._splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=200,
                length_function=len,
            )
        chunks = self._splitter.split_documents(documents)
        logger.info("Split %d documents into %d chunks", len(documents), len(chunks))
        return chunks

    def save_processed_documents(
        self,
        chunks: List[Any],
        output_path: Path,
        stats_path: Optional[Path] = None,
    ) -> None:
        """Write chunks and their statistics to JSON files."""
        data = [
            {"content": chunk.page_content, "metadata": chunk.metadata}
            for chunk in chunks
        ]
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        logger.info("Saved %d processed documents to %s", len(data), output_path)
        if stats_path is not None:
            save_statistics(calculate_statistics(chunks), stats_path)

    def create_faiss_index(self, chunks: List[Any], index_path: Path) -> Any:
        """Build and persist a FAISS index from chunks."""
        from langchain_community.vectorstores import FAISS

        vector_store = FAISS.from_documents(chunks, self.embeddings)
        index_path.mkdir(parents=True, exist_ok=True)
        vector_store.save_local(str(index_path))
        logger.info("FAISS index saved to %s", index_path)
        return vector_store

    def load_faiss_index(self, index_path: Path) -> Optional[Any]:
        """Load an existing FAISS index, returning ``None`` on failure."""
        try:
            from langchain_community.vectorstores import FAISS

            vector_store = FAISS.load_local(
                str(index_path),
                self.embeddings,
                allow_dangerous_deserialization=True,
            )
            logger.info("Loaded FAISS index from %s", index_path)
            return vector_store
        except Exception as exc:
            logger.exception("Error loading FAISS index %s: %s", index_path, exc)
            return None
