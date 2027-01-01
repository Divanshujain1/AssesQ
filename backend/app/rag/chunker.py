"""Owner: P3 - Metadata-rich chunker (institution_id, course_id, source, page)."""

from __future__ import annotations

from typing import Any

from app.rag.chunking import CHUNKERS, chunk_document
from app.rag.chunking.config import is_forbidden_document
from app.rag.config import load_settings

REQUIRED_FIELDS = ("text", "doc_id", "institution_id", "course_id", "source")


def validate_record(record: dict[str, Any]) -> dict[str, Any]:
    missing = [field for field in REQUIRED_FIELDS if not str(record.get(field) or "").strip()]
    if missing:
        raise ValueError(f"Chunk record missing required fields: {', '.join(missing)}")
    if is_forbidden_document(record):
        raise ValueError(
            "Answer keys and hidden tests must never be indexed into shared RAG."
        )
    text = str(record["text"]).strip()
    if not text:
        raise ValueError("Cannot chunk an empty document.")
    return {**record, "text": text}


def chunk_course_document(
    record: dict[str, Any],
    strategy: str | None = None,
) -> list[dict[str, Any]]:
    clean = validate_record(record)
    chosen = strategy or load_settings().chunk_strategy
    return chunk_document(clean, chosen)


__all__ = ["CHUNKERS", "chunk_course_document", "chunk_document", "validate_record"]
