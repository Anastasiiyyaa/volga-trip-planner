"""Domain-level errors and structural typing protocols."""

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Protocol, Sequence


class DomainError(Exception):
    """An error raised by the domain layer with an HTTP status hint."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class TranslationPort(Protocol):
    def translate_text(self, text: str, lang: str) -> str:
        ...

    def translate_payload(
        self, payload: Any, fields: Sequence[str], lang: str
    ) -> Any:
        ...


class AttractionSource(Protocol):
    def all(self) -> List[Any]:
        ...


class RagPort(Protocol):
    async def answer(self, query: str, top_k: int = 4) -> str:
        ...


class RowRepository(Protocol):
    def read_rows(
        self, path: Any, require_id: bool = True, missing_ok: bool = True
    ) -> List[Mapping[str, Any]]:
        ...

    def append_row(self, path: Any, values: Sequence[Any], headers: Sequence[str]) -> None:
        ...


class VectorStorePort(Protocol):
    def as_retriever(self, **kwargs: Any) -> Any:
        ...

    def similarity_search(self, query: str, k: int = 4) -> List[Any]:
        ...


class RagClientPort(Protocol):
    @property
    def available(self) -> bool:
        ...

    async def answer(self, query: str, top_k: int = 4) -> str:
        ...


__all__ = [
    "AttractionSource",
    "DomainError",
    "RagClientPort",
    "RagPort",
    "RowRepository",
    "TranslationPort",
    "VectorStorePort",
    "Optional",
]
