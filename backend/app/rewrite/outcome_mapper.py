"""Owner: P3 - Suggest question-to-CO maps from approved outcomes and course RAG."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.rewrite.outcome_errors import OutcomeError
from app.rewrite.p2_bridge import load_llm_completer
from app.rewrite.rag_context import retrieve_rewrite_context
from app.rewrite.schemas import Citation

PROMPT_VERSION = "p3-outcome-map-v1"


class MappingLLMOutput(BaseModel):
    co_ids: list[str] = Field(default_factory=list)
    reason: str = ""


STOPWORDS = {
    "a",
    "an",
    "and",
    "for",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9_]+", (text or "").lower()) if token not in STOPWORDS}


def suggest_course_outcomes(
    *,
    question_text: str,
    approved_outcomes: list[dict[str, Any]],
    citations: list[Citation],
    declared_outcomes: list[str] | None = None,
) -> tuple[list[str], list[dict[str, Any]], str]:
    approved_ids = {str(item["co_id"]) for item in approved_outcomes if item.get("approved", True)}
    if not approved_ids:
        raise OutcomeError("no_approved_outcomes", "Faculty-approved course outcomes are required.")

    question_tokens = _tokens(question_text)
    scored: list[tuple[float, str, str]] = []
    evidence: list[dict[str, Any]] = []
    for outcome in approved_outcomes:
        co_id = str(outcome["co_id"])
        if co_id not in approved_ids:
            continue
        description = str(outcome.get("description") or "")
        co_tokens = _tokens(f"{co_id} {description}")
        overlap = question_tokens & co_tokens
        supporting = [
            citation.chunk_id
            for citation in citations
            if (_tokens(citation.text) & question_tokens) and (_tokens(citation.text) & co_tokens)
        ]
        declared = co_id in (declared_outcomes or [])
        score = float(len(overlap) + (2 if supporting else 0) + (3 if declared else 0))
        if score <= 0:
            continue
        scored.append((score, co_id, description))
        evidence.append(
            {
                "co_id": co_id,
                "overlap_terms": sorted(overlap),
                "declared_on_question": declared,
                "citation_chunk_ids": supporting or [citation.chunk_id for citation in citations[:1]],
            }
        )

    completer = load_llm_completer()
    execution = "mock"
    suggested = [co_id for _score, co_id, _description in sorted(scored, reverse=True)]
    if completer is not None:
        execution = "mock" if getattr(completer, "labelled_mock", False) else "p2"
        prompt = (
            "Map the question to zero or more approved course outcomes. "
            "Return only co_id values from the approved list. Do not invent outcomes.\n"
            f"Approved outcomes: {sorted(approved_ids)}\n"
            f"Question: {question_text}\n"
            f"Retrieved context: {' '.join(citation.text for citation in citations)[:1200]}"
        )
        try:
            raw = completer(model="mock-outcome-map", prompt=prompt, schema=MappingLLMOutput)
        except TypeError:
            raw = completer(prompt)
        payload = raw.data if hasattr(raw, "data") else raw
        try:
            parsed = payload if isinstance(payload, MappingLLMOutput) else MappingLLMOutput.model_validate(payload)
        except (ValidationError, ValueError, TypeError) as exc:
            raise OutcomeError("llm_failed", f"Outcome mapping LLM returned an invalid payload: {exc}") from exc
        invented = [co_id for co_id in parsed.co_ids if co_id not in approved_ids]
        if invented:
            raise OutcomeError(
                "invented_outcome",
                "Mapper proposed course outcomes that faculty have not approved.",
                details={"co_ids": invented},
            )
        suggested = list(dict.fromkeys(parsed.co_ids))
        evidence.append({"source": "llm", "reason": parsed.reason, "co_ids": suggested})

    suggested = [co_id for co_id in suggested if co_id in approved_ids]
    return suggested, evidence, execution


def retrieve_mapping_citations(
    *,
    course_id: str,
    institution_id: str,
    query: str,
    actor_id: str = "faculty",
) -> list[Citation]:
    return retrieve_rewrite_context(
        course_id=course_id,
        institution_id=institution_id,
        query=query,
        actor_id=actor_id,
        actor_role="faculty",
    )
