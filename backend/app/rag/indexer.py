"""Owner: P3 - Index approved course material into the hybrid store. Keys stay out."""

from __future__ import annotations

from typing import Any

from app.rag.chunker import chunk_course_document
from app.rag.embeddings import embed_texts
from app.rag.index_stamp import assert_compatible_index
from app.rag.store import get_store


def index_document(
    *,
    course_id: str,
    institution_id: str,
    source: str,
    text: str,
    doc_id: str,
    page: int | None = None,
    doc_kind: str = "course_material",
    strategy: str | None = None,
    reindex: bool = False,
) -> list[dict[str, Any]]:
    record = {
        "course_id": course_id,
        "institution_id": institution_id,
        "source": source,
        "text": text,
        "doc_id": doc_id,
        "page": page,
        "doc_kind": doc_kind,
        "is_answer_key": False,
    }
    chunks = chunk_course_document(record, strategy=strategy)
    if not chunks:
        return []
    assert_compatible_index()
    store = get_store()
    if reindex:
        store.delete_document(course_id, doc_id)
    vectors = embed_texts([chunk["text"] for chunk in chunks])
    store.upsert(chunks, vectors)
    return chunks
