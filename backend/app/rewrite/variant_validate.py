"""Owner: P3 - Structural variant validation. Semantic equivalence is never auto-proven."""

from __future__ import annotations

import re
from typing import Any

from app.rewrite.variant_schemas import VariantRecord, VariantRequest

SOLUTION_MARKERS = ("answer key", "correct answer", "hidden test", "the solution is")


def normalize_structure(text: str) -> str:
    cleaned = (text or "").lower()
    cleaned = re.sub(r"\d+", "#", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def freeze_inputs(values: list[Any]) -> tuple[str, ...]:
    return tuple(repr(item) for item in values)


def validate_variant(
    request: VariantRequest,
    variant: VariantRecord,
    *,
    accepted: list[VariantRecord],
    retrieved_ids: set[str],
    seen_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    warnings: list[dict[str, Any]] = []
    if variant.marks != request.marks:
        warnings.append({"code": "marks_changed", "message": "Variant changed maximum marks."})
    if list(variant.outcomes) != list(request.outcomes):
        warnings.append({"code": "outcomes_changed", "message": "Variant changed learning outcomes."})
    if variant.question_type != request.question_type:
        warnings.append({"code": "type_changed", "message": "Variant changed question type."})
    if variant.rubric != request.rubric:
        warnings.append({"code": "rubric_changed", "message": "Variant changed rubric criteria."})
    if variant.time_minutes != request.time_minutes:
        warnings.append({"code": "time_changed", "message": "Variant changed time expectations."})
    if variant.ai_policy != request.ai_policy:
        warnings.append({"code": "policy_changed", "message": "Variant changed the assignment AI-use policy."})
    if (variant.complexity or None) != (request.complexity or None):
        warnings.append({"code": "complexity_changed", "message": "Variant changed intended complexity."})

    fabricated = [c.chunk_id for c in variant.citations if c.chunk_id not in retrieved_ids]
    if fabricated:
        warnings.append(
            {
                "code": "fabricated_citation",
                "message": "Variant cited chunks that were not retrieved.",
                "chunk_ids": fabricated,
            }
        )
    if retrieved_ids and not variant.citations:
        warnings.append(
            {
                "code": "missing_citation",
                "message": "Variant returned no citations despite retrieved course material.",
            }
        )
    if not retrieved_ids:
        warnings.append(
            {
                "code": "no_retrieval",
                "message": "No course citations were retrieved; faculty must review grounding.",
            }
        )

    lowered = variant.text.lower()
    if any(marker in lowered for marker in SOLUTION_MARKERS):
        warnings.append({"code": "solution_leak", "message": "Variant text contains a solution or answer key."})

    if variant.text.strip() == request.text.strip():
        warnings.append({"code": "exact_duplicate", "message": "Variant duplicates the source question."})
    if any(existing.text.strip() == variant.text.strip() for existing in accepted):
        warnings.append({"code": "exact_duplicate", "message": "Variant duplicates another generated item."})

    if variant.question_type == "code":
        current_inputs = freeze_inputs(variant.inputs)
        if len(set(current_inputs)) < len(current_inputs):
            warnings.append({"code": "duplicate_inputs", "message": "Coding variant inputs are not distinct."})
        if seen_inputs is not None:
            overlap = [item for item in current_inputs if item in seen_inputs]
            if overlap:
                warnings.append(
                    {
                        "code": "duplicate_inputs",
                        "message": "Coding variant reused inputs from another generated item.",
                    }
                )
        same_inputs = any(freeze_inputs(existing.inputs) == current_inputs for existing in accepted)
        if same_inputs:
            warnings.append(
                {
                    "code": "structural_duplicate",
                    "message": "Variant is structurally redundant with another generated coding item.",
                }
            )
        if variant.verification_status == "pending":
            warnings.append(
                {
                    "code": "verification_pending",
                    "message": "Expected outputs are pending sandbox execution of the reference solution.",
                }
            )
        if variant.verification_status == "failed":
            warnings.append(
                {
                    "code": "unverifiable_cases",
                    "message": "One or more generated test cases could not be verified.",
                }
            )
    else:
        structure = normalize_structure(variant.text)
        if any(normalize_structure(existing.text) == structure for existing in accepted):
            warnings.append(
                {
                    "code": "structural_duplicate",
                    "message": "Variant is structurally redundant with another generated item.",
                }
            )
        if structure == normalize_structure(request.text):
            warnings.append(
                {
                    "code": "structural_duplicate",
                    "message": "Variant is structurally identical to the source question.",
                }
            )

    warnings.append(
        {
            "code": "structural_validation_only",
            "message": "Structural checks are recorded separately from semantic and difficulty review.",
        }
    )
    warnings.append(
        {
            "code": "equivalence_not_proven",
            "message": "Semantic equivalence remains a faculty judgment.",
        }
    )
    warnings.append(
        {
            "code": "difficulty_uncertain",
            "message": "Comparable difficulty was not verified automatically.",
        }
    )
    warnings.append(
        {
            "code": "faculty_review_required",
            "message": "Variants stay unapproved until faculty review.",
        }
    )
    return warnings


def blocking_codes(warnings: list[dict[str, Any]]) -> set[str]:
    return {
        item["code"]
        for item in warnings
        if item.get("code")
        in {
            "marks_changed",
            "outcomes_changed",
            "type_changed",
            "rubric_changed",
            "time_changed",
            "policy_changed",
            "complexity_changed",
            "fabricated_citation",
            "solution_leak",
            "exact_duplicate",
            "structural_duplicate",
            "duplicate_inputs",
        }
    }
