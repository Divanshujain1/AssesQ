"""Owner: P3 - Validate rewrite citations against the current institution-scoped index."""

from __future__ import annotations

from typing import Any

from app.rag.config import FORBIDDEN_DOC_KINDS
from app.rag.store import get_store
from app.rewrite.errors import RewriteError
from app.rewrite.rag_context import FORBIDDEN_SNIPPETS
from app.rewrite.schemas import Citation


def _as_citation(item: Citation | dict[str, Any]) -> Citation:
    return item if isinstance(item, Citation) else Citation(**item)


def indexed_chunks(course_id: str, institution_id: str) -> dict[str, dict[str, Any]]:
    rows = get_store().list_course_chunks(course_id, institution_id=institution_id)
    return {str(row.get("chunk_id") or ""): row for row in rows if row.get("chunk_id")}


def resolve_indexed_citations(
    citations: list[Citation | dict[str, Any]],
    *,
    course_id: str,
    institution_id: str,
) -> list[Citation]:
    """Keep approved citation IDs only when they still exist in the trusted index."""
    if not citations:
        return []
    indexed = indexed_chunks(course_id, institution_id)
    resolved: list[Citation] = []
    missing: list[str] = []
    restricted: list[str] = []
    stale: list[str] = []
    cross_scope: list[str] = []
    for raw in citations:
        citation = _as_citation(raw)
        chunk_id = citation.chunk_id
        hit = indexed.get(chunk_id)
        payload = (hit or {}).get("payload") or hit or {}
        if hit is None:
            # Distinguish a fabricated ID from a chunk that exists only on another campus/course.
            foreign = get_store().list_course_chunks(course_id)
            foreign_ids = {str(row.get("chunk_id") or "") for row in foreign}
            if chunk_id in foreign_ids:
                cross_scope.append(chunk_id)
            else:
                missing.append(chunk_id)
            continue
        stored_course = str(payload.get("course_id") or hit.get("course_id") or course_id)
        stored_institution = str(payload.get("institution_id") or hit.get("institution_id") or institution_id)
        if stored_course != course_id or stored_institution != institution_id:
            cross_scope.append(chunk_id)
            continue
        kind = str(payload.get("doc_kind") or hit.get("doc_kind") or "").lower()
        text = str(payload.get("text") or hit.get("text") or "")
        if kind in FORBIDDEN_DOC_KINDS or payload.get("is_answer_key") or any(marker in text.lower() for marker in FORBIDDEN_SNIPPETS):
            restricted.append(chunk_id)
            continue
        stored_source = str(payload.get("source") or hit.get("source") or "")
        stored_page = payload.get("page") if payload.get("page") is not None else hit.get("page")
        if citation.source and stored_source and citation.source != stored_source:
            stale.append(chunk_id)
            continue
        if citation.page is not None and stored_page is not None and int(citation.page) != int(stored_page):
            stale.append(chunk_id)
            continue
        if citation.text and text and citation.text.strip() != text.strip():
            stale.append(chunk_id)
            continue
        resolved.append(
            Citation(
                chunk_id=chunk_id,
                source=stored_source or citation.source,
                page=int(stored_page) if stored_page is not None and str(stored_page) != "" else citation.page,
                text=text or citation.text,
            )
        )
    if missing or restricted or stale or cross_scope:
        raise RewriteError(
            "fabricated_citation",
            "Source citations are not present in the current trusted course index.",
            details={
                "missing_or_deleted": missing,
                "stale": stale,
                "restricted": restricted,
                "cross_institution_or_course": cross_scope,
            },
        )
    return resolved
