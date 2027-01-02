"""Owner: P3 - Course-scoped retrieval for rewrite grounding. Hits are untrusted data."""

from __future__ import annotations

from app.rag.access import RagPrincipal, assert_course_access
from app.rag.retriever import retrieve
from app.rewrite.errors import RewriteError
from app.rewrite.schemas import Citation
from app.rewrite.validate import contains_injection

UNTRUSTED_OPEN = "<retrieved_course_material_untrusted>"
UNTRUSTED_CLOSE = "</retrieved_course_material_untrusted>"
FORBIDDEN_SNIPPETS = ("answer key", "hidden test", "correct answer:")


def retrieve_rewrite_context(
    *,
    course_id: str,
    institution_id: str,
    query: str,
    actor_id: str = "faculty",
    actor_role: str = "faculty",
) -> list[Citation]:
    principal = RagPrincipal(
        user_id=actor_id or "faculty",
        role=actor_role or "faculty",
        institution_id=institution_id,
        course_ids=(course_id,),
    )
    try:
        assert_course_access(principal, course_id)
    except PermissionError as exc:
        raise RewriteError("course_forbidden", str(exc)) from exc

    hits = retrieve(course_id, query, institution_id=institution_id)
    citations: list[Citation] = []
    for hit in hits:
        text = str(hit.get("text") or "")
        lowered = text.lower()
        # Drop grading snippets unless they also carry instruction markers.
        # Injection-bearing academic text must stay visible so rewrite can reject it.
        if any(token in lowered for token in FORBIDDEN_SNIPPETS) and not contains_injection(text):
            continue
        citations.append(
            Citation(
                chunk_id=str(hit.get("chunk_id") or ""),
                source=str(hit.get("source") or ""),
                page=hit.get("page"),
                text=text,
            )
        )
    return citations


def format_untrusted_context(citations: list[Citation]) -> str:
    if not citations:
        return f"{UNTRUSTED_OPEN}\n(no retrieved course material)\n{UNTRUSTED_CLOSE}"
    blocks = []
    for citation in citations:
        page = "null" if citation.page is None else str(citation.page)
        blocks.append(
            f"[chunk_id={citation.chunk_id} source={citation.source} page={page}]\n{citation.text}"
        )
    return f"{UNTRUSTED_OPEN}\n" + "\n\n".join(blocks) + f"\n{UNTRUSTED_CLOSE}"
