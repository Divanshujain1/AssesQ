"""Owner: P3 - Index approved academic pages through the existing RAG indexer."""

from __future__ import annotations

from app.ingest.classification import is_indexable_kind
from app.ingest.config import RAG_DOC_KIND
from app.ingest.errors import IngestError
from app.ingest.schemas import ClassificationDecision, ParsedDocument
from app.rag.indexer import index_document
from app.rag.store import get_store


def page_doc_id(doc_id: str, page: int | None) -> str:
    if page is None:
        return doc_id
    return f"{doc_id}#p{page}"


def delete_indexed_chunks(course_id: str, indexed_doc_ids: list[str], doc_id: str | None = None) -> None:
    store = get_store()
    seen: set[str] = set()
    for indexed_id in list(indexed_doc_ids) + ([doc_id] if doc_id else []):
        if not indexed_id or indexed_id in seen:
            continue
        store.delete_document(course_id, indexed_id)
        seen.add(indexed_id)


def index_approved_document(
    parsed: ParsedDocument,
    *,
    classification: ClassificationDecision,
    course_id: str,
    institution_id: str,
    source: str,
    doc_id: str,
    previous_indexed_ids: list[str] | None = None,
) -> list[str]:
    if not classification.index_allowed or not is_indexable_kind(classification.confirmed_kind):
        raise IngestError(
            "indexing_forbidden",
            classification.reason or "This document kind is not approved for RAG indexing.",
            details={"kind": classification.confirmed_kind},
        )

    rag_kind = RAG_DOC_KIND[classification.confirmed_kind]
    delete_indexed_chunks(course_id, previous_indexed_ids or [], doc_id)

    indexed_ids: list[str] = []
    pages = [page for page in parsed.pages if page.text.strip()]
    if not pages:
        raise IngestError("empty_extraction", "Cannot index a document with no extracted text.")

    for page in pages:
        indexed_id = page_doc_id(doc_id, page.page)
        index_document(
            course_id=course_id,
            institution_id=institution_id,
            source=source,
            text=page.text,
            doc_id=indexed_id,
            page=page.page,
            doc_kind=rag_kind,
            strategy="structure_aware",
            reindex=True,
        )
        indexed_ids.append(indexed_id)
    return indexed_ids
