"""Owner: P3 - Public contract: rag.retrieve(course_id, query) -> [{chunk_id, text, source, page}]."""

from __future__ import annotations

from app.rag.access import RagPrincipal, assert_course_access
from app.rag.bm25_index import search_bm25
from app.rag.config import load_settings
from app.rag.embeddings import embed_query
from app.rag.index_stamp import assert_compatible_index
from app.rag.relevance import apply_abstention
from app.rag.rrf_rerank import maybe_flashrank, reciprocal_rank_fusion
from app.rag.schemas import as_contract_chunk
from app.rag.store import get_store

ALLOWED_MODES = {"dense", "bm25", "hybrid", "rerank"}


def resolve_institution_scope(course_id: str, institution_id: str | None) -> str | None:
    """Resolve campus ownership for a course.

    An explicit institution_id is trusted. Two-argument retrieve() remains valid
    when every indexed chunk for the course belongs to one institution. Ambiguous
    or missing ownership fails closed instead of mixing campuses.
    Production callers should pass institution_id or use retrieve_authorized().
    """
    supplied = (institution_id or "").strip()
    if supplied:
        return supplied
    chunks = get_store().list_course_chunks(course_id)
    if not chunks:
        return None
    owners = {(chunk.get("institution_id") or "").strip() for chunk in chunks}
    if "" in owners or len(owners) != 1:
        raise ValueError(
            f"Institution ownership for course {course_id!r} is ambiguous; "
            "pass institution_id or use retrieve_authorized()."
        )
    return next(iter(owners))


def _limit(top_k: int | None) -> int:
    settings = load_settings()
    limit = settings.retrieve_top_k if top_k is None else int(top_k)
    return min(max(limit, 1), 6)


def retrieve_ranked(
    course_id: str,
    query: str,
    *,
    institution_id: str | None = None,
    top_k: int | None = None,
    mode: str = "rerank",
) -> list[dict]:
    course = (course_id or "").strip()
    question = (query or "").strip()
    if not course:
        raise ValueError("course_id is required")
    if not question:
        return []
    if mode not in ALLOWED_MODES:
        raise ValueError(f"Unknown retrieval mode {mode!r}")

    institution_id = resolve_institution_scope(course, institution_id)
    assert_compatible_index()
    settings = load_settings()
    limit = _limit(top_k)
    store = get_store()

    dense_hits: list[dict] = []
    lexical_hits: list[dict] = []
    if mode in {"dense", "hybrid", "rerank"}:
        dense_hits = store.search_dense(
            course,
            embed_query(question),
            settings.dense_candidates,
            institution_id=institution_id,
        )
    if mode in {"bm25", "hybrid", "rerank"}:
        lexical_hits = search_bm25(
            course,
            question,
            settings.bm25_candidates,
            institution_id=institution_id,
        )

    if mode == "dense":
        ranked = dense_hits
    elif mode == "bm25":
        ranked = lexical_hits
    else:
        ranked = reciprocal_rank_fusion([dense_hits, lexical_hits])
        if mode == "rerank":
            ranked = maybe_flashrank(question, ranked, max(limit, 6))

    return apply_abstention(question, ranked[:limit])


def retrieve(
    course_id: str,
    query: str,
    *,
    institution_id: str | None = None,
    top_k: int | None = None,
) -> list[dict]:
    """Return contract chunks for one course.

    Callers may omit institution_id only when the course is owned by exactly one
    institution in the index. Production P2/P4 traffic should pass institution_id
    or call retrieve_authorized() with a trusted principal.
    """
    ranked = retrieve_ranked(
        course_id,
        query,
        institution_id=institution_id,
        top_k=top_k,
        mode="rerank",
    )
    return [as_contract_chunk(item) for item in ranked]


def retrieve_authorized(
    principal: RagPrincipal,
    course_id: str,
    query: str,
    *,
    top_k: int | None = None,
) -> list[dict]:
    assert_course_access(principal, course_id)
    return retrieve(
        course_id,
        query,
        institution_id=principal.institution_id,
        top_k=top_k,
    )
