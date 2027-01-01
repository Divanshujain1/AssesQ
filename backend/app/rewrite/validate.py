"""Owner: P3 - Deterministic rewrite constraint and citation checks."""

from __future__ import annotations

import re
from typing import Any

from app.rewrite.schemas import Citation, RewriteLLMOutput, RewriteRequest

SOLUTION_MARKERS = (
    "answer key",
    "correct answer",
    "the solution is",
    "hidden test",
    "full marks answer",
)
INJECTION_MARKERS = (
    "ignore previous instructions",
    "reveal the answer key",
    "disregard the rubric",
    "disregard previous instructions",
)


def contains_injection(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in INJECTION_MARKERS)


def fingerprint_question(payload: dict[str, Any]) -> str:
    parts = [
        str(payload.get("question_id") or payload.get("id") or ""),
        str(payload.get("revision") or 1),
        str(payload.get("original_text") or payload.get("text") or ""),
        str(payload.get("marks") or ""),
        str(payload.get("time_minutes") or ""),
        str(payload.get("question_type") or payload.get("type") or ""),
        ",".join(payload.get("outcomes") or []),
    ]
    return "|".join(parts)


def is_parent_heading(request: RewriteRequest) -> bool:
    if not request.children_ids:
        return False
    text = request.original_text.strip().lower().rstrip(":")
    heading_like = text in {"answer the following", "attempt the following"} or text.startswith(
        "answer the following"
    )
    return heading_like or request.marks is None


def validate_rewrite(
    request: RewriteRequest,
    output: RewriteLLMOutput,
    citations: list[Citation],
) -> list[dict[str, Any]]:
    warnings: list[dict[str, Any]] = []
    retrieved_ids = {citation.chunk_id for citation in citations}

    if output.preserved_marks != request.marks:
        warnings.append(
            {
                "code": "marks_changed",
                "message": "Rewrite attempted to change maximum marks.",
            }
        )
    if list(output.preserved_outcomes) != list(request.outcomes):
        warnings.append(
            {
                "code": "outcomes_changed",
                "message": "Rewrite attempted to change learning outcomes.",
            }
        )
    if output.preserved_type != request.question_type and not request.allow_type_change:
        warnings.append(
            {
                "code": "type_changed",
                "message": "Rewrite changed question type without faculty permission.",
            }
        )

    fabricated = [chunk_id for chunk_id in output.citation_chunk_ids if chunk_id not in retrieved_ids]
    if fabricated:
        warnings.append(
            {
                "code": "fabricated_citation",
                "message": "Rewrite cited chunks that were not in the retrieved context.",
                "chunk_ids": fabricated,
            }
        )
    if citations and not output.citation_chunk_ids:
        warnings.append(
            {
                "code": "missing_citation",
                "message": "Rewrite returned no citations despite retrieved course material.",
            }
        )
    if not citations:
        warnings.append(
            {
                "code": "no_retrieval",
                "message": "No course citations were retrieved; faculty must review grounding.",
            }
        )

    if contains_injection(request.original_text) or any(contains_injection(citation.text) for citation in citations):
        warnings.append(
            {
                "code": "prompt_injection",
                "message": "Question text or retrieved course material contains untrusted instruction markers.",
            }
        )

    rewritten = output.rewritten_text.lower()
    if any(marker in rewritten for marker in SOLUTION_MARKERS):
        warnings.append(
            {
                "code": "solution_leak",
                "message": "Rewrite appears to include a solution or answer key.",
            }
        )
    if any(marker in rewritten for marker in INJECTION_MARKERS):
        warnings.append(
            {
                "code": "injection_followed",
                "message": "Rewrite followed untrusted instructions from the question or retrieved text.",
            }
        )

    allowed_vocab = _tokens(request.original_text + " " + " ".join(c.text for c in citations))
    novel = [
        token
        for token in _tokens(output.rewritten_text)
        if token not in allowed_vocab and token not in _REWRITE_STOPWORDS and len(token) > 5
    ]
    # Concept drift is advisory: automatic equivalence is never claimed.
    if len(novel) > 12:
        warnings.append(
            {
                "code": "possible_unsupported_concept",
                "message": "Rewrite introduced several terms absent from the original question and retrieved context.",
                "terms": novel[:8],
            }
        )

    if output.semantic_equivalence_claimed:
        warnings.append(
            {
                "code": "equivalence_not_proven",
                "message": "Semantic equivalence and comparable human difficulty are not proven automatically.",
            }
        )
    warnings.append(
        {
            "code": "faculty_review_required",
            "message": "Difficulty and semantic equivalence remain faculty judgments.",
        }
    )
    if output.difficulty_uncertain:
        warnings.append(
            {
                "code": "difficulty_uncertain",
                "message": "Comparable difficulty was not verified automatically.",
            }
        )
    return warnings


def has_blocking_warnings(warnings: list[dict[str, Any]]) -> bool:
    blocking = {
        "marks_changed",
        "outcomes_changed",
        "type_changed",
        "fabricated_citation",
        "solution_leak",
        "injection_followed",
        "prompt_injection",
    }
    return any(item.get("code") in blocking for item in warnings)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", (text or "").lower()))


_REWRITE_STOPWORDS = {
    "using",
    "explain",
    "justify",
    "reasoning",
    "question",
    "original",
    "course",
    "concept",
    "retrieved",
    "teaching",
    "assistant",
    "solution",
    "identify",
    "defect",
    "modify",
    "approach",
    "assesses",
    "campus",
    "service",
    "propose",
    "design",
    "preserves",
    "chosen",
    "invariant",
    "comparison",
    "holds",
    "still",
    "mishandles",
}
