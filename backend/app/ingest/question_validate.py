"""Owner: P3 - Validate numbering, marks totals, and optional groups without inventing values."""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.ingest.question_schemas import ExtractionResult, QuestionRecord


def _leaf_questions(questions: list[QuestionRecord]) -> list[QuestionRecord]:
    parents = {question.parent_id for question in questions if question.parent_id}
    return [question for question in questions if question.id not in {q.id for q in questions if q.children_ids} or not question.children_ids]


def _countable_marks(questions: list[QuestionRecord]) -> tuple[float | None, list[dict[str, Any]]]:
    warnings: list[dict[str, Any]] = []
    by_id = {question.id: question for question in questions}
    total = 0.0
    known = False
    seen_or: set[str] = set()
    optional_groups: dict[str, list[QuestionRecord]] = {}

    for question in questions:
        if question.children_ids:
            child_marks = [by_id[child_id].marks for child_id in question.children_ids if child_id in by_id]
            if question.marks is not None and all(mark is not None for mark in child_marks):
                child_sum = sum(float(mark) for mark in child_marks if mark is not None)
                if abs(child_sum - float(question.marks)) > 1e-6:
                    warnings.append(
                        {
                            "code": "marks_mismatch",
                            "question_id": question.id,
                            "message": (
                                f"Question {question.number or question.id} lists {question.marks} marks "
                                f"but subquestions sum to {child_sum}."
                            ),
                        }
                    )
            continue
        if question.or_group:
            optional_groups.setdefault(question.or_group, []).append(question)
            continue
        if question.optional and question.section:
            optional_groups.setdefault(question.section, []).append(question)
            continue
        if question.marks is None:
            warnings.append(
                {
                    "code": "missing_marks",
                    "question_id": question.id,
                    "message": f"Marks were not found for question {question.number or question.id}.",
                }
            )
            continue
        total += float(question.marks)
        known = True

    for group, members in optional_groups.items():
        marks = [member.marks for member in members]
        if any(mark is None for mark in marks):
            warnings.append(
                {
                    "code": "optional_marks_incomplete",
                    "message": f"Optional group {group} has questions without marks; totals were not invented.",
                }
            )
            continue
        # OR / optional groups contribute the maximum alternative, not the sum.
        total += max(float(mark) for mark in marks if mark is not None)
        known = True
        seen_or.add(group)

    return (total if known else None), warnings


def validate_extraction(result: ExtractionResult) -> ExtractionResult:
    warnings = list(result.warnings)
    numbers = [question.number for question in result.questions if question.number]
    counts = Counter(numbers)
    for number, count in counts.items():
        if count > 1:
            warnings.append(
                {
                    "code": "duplicate_number",
                    "message": f"Question number {number} appears {count} times.",
                    "number": number,
                }
            )
            for question in result.questions:
                if question.number == number:
                    question.needs_review = True
                    if "duplicate_number" not in question.review_flags:
                        question.review_flags.append("duplicate_number")

    for question in result.questions:
        if not question.number and "missing_number" not in question.review_flags:
            question.needs_review = True
            question.review_flags.append("missing_number")
            warnings.append(
                {
                    "code": "missing_number",
                    "question_id": question.id,
                    "message": "A question is missing a detectable number.",
                }
            )
        if question.children_ids and "missing_marks" in question.review_flags:
            question.review_flags = [flag for flag in question.review_flags if flag != "missing_marks"]
            question.needs_review = bool(question.review_flags)
        if question.marks is None and not question.children_ids:
            question.needs_review = True
            if "missing_marks" not in question.review_flags:
                question.review_flags.append("missing_marks")

    computed, mark_warnings = _countable_marks(result.questions)
    warnings.extend(mark_warnings)
    declared = result.paper.declared_total_marks
    if declared is not None and computed is not None and abs(declared - computed) > 1e-6:
        warnings.append(
            {
                "code": "total_marks_mismatch",
                "message": f"Declared paper total is {declared}, computed countable total is {computed}.",
            }
        )

    result.warnings = warnings
    result.marks_summary = {
        "declared_total_marks": declared,
        "computed_total_marks": computed,
        "question_count": len(result.questions),
        "review_count": sum(1 for question in result.questions if question.needs_review),
    }
    return result
