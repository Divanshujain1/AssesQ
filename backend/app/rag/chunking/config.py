"""Shared chunk helpers converted from HHG Task 2 metadata packing."""

from __future__ import annotations

from typing import Any

from app.rag.config import DEFAULT_CHUNKING, FORBIDDEN_DOC_KINDS


def load_chunking_config() -> dict[str, Any]:
    return DEFAULT_CHUNKING


def is_forbidden_document(record: dict[str, Any]) -> bool:
    kind = str(record.get("doc_kind") or "").strip().lower()
    if kind in FORBIDDEN_DOC_KINDS:
        return True
    return bool(record.get("is_answer_key"))


def base_metadata(record: dict[str, Any]) -> dict[str, Any]:
    page = record.get("page")
    return {
        "doc_id": record["doc_id"],
        "institution_id": record["institution_id"],
        "course_id": record["course_id"],
        "source": record["source"],
        "page": int(page) if page is not None and str(page) != "" else None,
        "doc_kind": str(record.get("doc_kind") or "course_material"),
        "is_answer_key": is_forbidden_document(record),
    }


def make_chunk(
    record: dict[str, Any],
    text: str,
    index: int,
    strategy: str,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    metadata = base_metadata(record)
    if extra_metadata:
        metadata.update(extra_metadata)
    return {
        "chunk_id": f"{record['course_id']}:{record['doc_id']}:c{index}",
        "text": text,
        "metadata": metadata,
        "strategy": strategy,
    }
