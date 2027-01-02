"""Protocols for cross-owner calls and provider adapters."""

from __future__ import annotations

from typing import Any, Protocol, Sequence, TypeVar

T = TypeVar("T")


class LLMComplete(Protocol):
    def complete(self, model: str, prompt: str, schema: type[T], **kwargs: Any) -> Any: ...


class RAGRetrieve(Protocol):
    def retrieve(self, course_id: str, query: str, **kwargs: Any) -> Sequence[dict[str, Any]]: ...


class SandboxRun(Protocol):
    def run(self, code: str, language: str, tests: Sequence[dict[str, Any]] | Sequence[str]) -> Any: ...
