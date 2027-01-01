"""Owner: P3 - RetrievedChunk and GapSummary schemas."""

from __future__ import annotations

from typing import Any, TypedDict


class RetrievedChunk(TypedDict):
    chunk_id: str
    text: str
    source: str
    page: int | None


def as_contract_chunk(item: dict[str, Any]) -> RetrievedChunk:
    page = item.get("page")
    return {
        "chunk_id": str(item.get("chunk_id") or ""),
        "text": str(item.get("text") or ""),
        "source": str(item.get("source") or ""),
        "page": int(page) if page is not None and str(page) != "" else None,
    }
