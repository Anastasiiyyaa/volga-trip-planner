"""RAG client: lazy FAISS load, lazy GigaChat client and QA fallback."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, List, Optional

from rag.document_formatting import format_docs
from repositories.faiss_repo import FaissRepository

logger = logging.getLogger(__name__)


class RagService:
    """Answer questions using a local FAISS index and optional GigaChat LLM.

    Construction is cheap: neither the vector store nor the LLM is created
    until the first ``answer`` call.
    """

    def __init__(
        self,
        faiss_repository: FaissRepository,
        index_path: Path,
        embedding_model: str,
        credentials: str,
        model: str,
        base_url: str,
    ) -> None:
        self._repository = faiss_repository
        self._index_path = index_path
        self._embedding_model = embedding_model
        self._credentials = credentials
        self._model = model
        self._base_url = base_url
        self._vector_store: Optional[Any] = None
        self._retriever: Optional[Any] = None
        self._chain: Optional[Any] = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        """The service instance is ready to try answering."""
        return True

    def _ensure_loaded(self) -> Any:
        if self._vector_store is not None:
            return self._vector_store
        with self._lock:
            if self._vector_store is not None:
                return self._vector_store
            store = self._repository.load(self._index_path, self._embedding_model)
            if store is None:
                raise RuntimeError("FAISS index not found or failed to load")
            self._vector_store = store
            self._retriever = store.as_retriever(
                search_type="mmr",
                search_kwargs={"k": 4, "fetch_k": 20, "lambda_mult": 0.4},
            )
            self._init_chain()
            return store

    def _init_chain(self) -> None:
        """Create the GigaChat-backed chain, or leave it ``None`` for fallback."""
        if not self._credentials:
            logger.warning("GigaChat credentials not set; using fallback answers")
            return
        try:
            from langchain_core.output_parsers import StrOutputParser
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.runnables import (
                RunnableLambda,
                RunnablePassthrough,
            )
            from langchain_gigachat import GigaChat

            llm = GigaChat(
                model=self._model,
                temperature=0.3,
                verify_ssl_certs=False,
                credentials=self._credentials,
                base_url=self._base_url,
            )
            _ = llm._client  # Initialise the client in the calling thread.
            logger.info("GigaChat client initialised")

            prompt_template = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        "Ты — опытный консультант по туризму в Поволжье и по его истории, культуре и т.д. "
                        "Отвечай по делу, опираясь на ИСТОЧНИКИ. "
                        "Если информации недостаточно, можешь кратко дополнить ответ общими знаниями, "
                        "но отметь это фразой: 'По общим сведениям.' "
                        "Если вопрос не относится к туризму, истории или культуре Поволжья, "
                        "вежливо сообщи, что это вне твоей компетенции, и предложи уточнить запрос. "
                        "В конце укажи, какие источники использованы "
                        "(например, [<название источника>]).",
                    ),
                    (
                        "user",
                        "КОНТЕКСТ (ИСТОЧНИКИ):\n{context}\n\n"
                        "Вопрос пользователя:\n{question}\n\nДай ответ как гид:",
                    ),
                ]
            )
            self._chain = (
                {
                    "context": self._retriever | RunnableLambda(format_docs),
                    "question": RunnablePassthrough(),
                }
                | prompt_template
                | llm
                | StrOutputParser()
            )
        except Exception as exc:
            logger.exception("Failed to initialise GigaChat: %s", exc)
            self._chain = None

    async def answer(self, query: str, top_k: int = 4) -> str:
        """Answer a question, falling back to extracted QA documents."""
        store = self._ensure_loaded()
        try:
            docs = self._retriever.invoke(query)
        except Exception as exc:
            logger.exception("Retriever invocation failed: %s", exc)
            try:
                docs = store.similarity_search(query, k=top_k)
            except Exception as search_exc:
                logger.exception("similarity_search failed: %s", search_exc)
                return "Ошибка при поиске в базе знаний."

        if self._chain is not None:
            try:
                return str(await self._chain.ainvoke(query))
            except Exception as exc:
                logger.exception("GigaChat invocation failed: %s", exc)

        return self._fallback_answer(store, query, top_k)

    @staticmethod
    def _fallback_answer(store: Any, query: str, top_k: int) -> str:
        """Extract an answer from QA documents when no LLM is available."""
        try:
            results = store.similarity_search(query, k=top_k)
            for doc in results:
                if doc.metadata.get("type") == "qa":
                    question = ""
                    answer = ""
                    for line in doc.page_content.splitlines():
                        if line.startswith("ВОПРОС:"):
                            question = line.split(":", 1)[1].strip()
                        elif line.startswith("ОТВЕТ:"):
                            answer = line.split(":", 1)[1].strip()
                    if question and answer:
                        return (
                            f"**Вопрос:** {question}\n\n**Ответ:** {answer}\n\n"
                            f"[Источник: {doc.metadata.get('source', 'unknown')}]"
                        )
                    preview = doc.page_content[:300].replace("\n", " ")
                    return (
                        "Найден документ, но не удалось извлечь ответ:\n\n"
                        f"{preview}\n\n[Источник: {doc.metadata.get('source', 'unknown')}]"
                    )
            previews: List[str] = []
            for doc in results[:2]:
                preview_text = doc.page_content[:200].replace("\n", " ")
                previews.append(
                    f"[{doc.metadata.get('source', '-')}] {preview_text}..."
                )
            return (
                "Не удалось получить полный ответ от LLM. Вот найденные фрагменты:\n\n"
                + "\n\n".join(previews)
            )
        except Exception as exc:
            logger.exception("Fallback search error: %s", exc)
            return "Ошибка при формировании ответа (fallback)."
