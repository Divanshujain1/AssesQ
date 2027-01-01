"""Owner: P3 - Question records compatible with docs/CONTRACTS.md, plus review provenance."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

QuestionType = Literal["code", "written", "design"]
ReviewStatus = Literal["extracted", "corrected", "approved", "rejected"]

CONTRACT_FIELDS = ("id", "text", "marks", "time_minutes", "outcomes", "type", "rubric")


@dataclass
class RubricCriterion:
    criterion: str
    marks: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class QuestionRecord:
    id: str
    text: str
    marks: float | None = None
    time_minutes: int | None = None
    outcomes: list[str] = field(default_factory=list)
    type: str | None = None
    rubric: list[dict[str, Any]] = field(default_factory=list)
    number: str = ""
    parent_id: str | None = None
    children_ids: list[str] = field(default_factory=list)
    page: int | None = None
    pages: list[int] = field(default_factory=list)
    source: str = ""
    doc_id: str = ""
    original_text: str = ""
    numbering_style: str = ""
    optional: bool = False
    or_group: str | None = None
    section: str | None = None
    shared_context: str | None = None
    needs_review: bool = False
    review_flags: list[str] = field(default_factory=list)
    review_status: str = "extracted"
    extraction_method: str = "deterministic"
    corrected: dict[str, Any] | None = None

    def as_contract(self) -> dict[str, Any]:
        current = self.effective()
        return {field: current.get(field) for field in CONTRACT_FIELDS}

    def effective(self) -> dict[str, Any]:
        payload = self.as_dict()
        if self.corrected:
            payload.update({key: value for key, value in self.corrected.items() if key in CONTRACT_FIELDS or key in {"number"}})
        return payload

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def solver_payload(self) -> dict[str, Any]:
        current = self.effective()
        return {
            "id": current["id"],
            "question_text": current["text"],
            "marks": current["marks"],
            "time_minutes": current["time_minutes"],
            "type": current["type"],
        }


@dataclass
class PaperMetadata:
    title: str | None = None
    course: str | None = None
    duration_minutes: int | None = None
    declared_total_marks: float | None = None
    instructions: list[str] = field(default_factory=list)
    sections: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExtractionResult:
    questions: list[QuestionRecord]
    paper: PaperMetadata
    warnings: list[dict[str, Any]] = field(default_factory=list)
    unmatched_content: list[str] = field(default_factory=list)
    marks_summary: dict[str, Any] = field(default_factory=dict)
    extraction_method: str = "deterministic"

    def as_dict(self) -> dict[str, Any]:
        return {
            "questions": [question.as_dict() for question in self.questions],
            "paper": self.paper.as_dict(),
            "warnings": self.warnings,
            "unmatched_content": self.unmatched_content,
            "marks_summary": self.marks_summary,
            "extraction_method": self.extraction_method,
        }


def validate_question_record(payload: dict[str, Any]) -> dict[str, Any]:
    missing = [field for field in ("id", "text") if not str(payload.get(field) or "").strip()]
    if missing:
        raise ValueError(f"Question record missing required fields: {', '.join(missing)}")
    qtype = payload.get("type")
    if qtype not in {None, "", "code", "written", "design"}:
        raise ValueError(f"Unsupported question type {qtype!r}")
    outcomes = payload.get("outcomes") or []
    if not isinstance(outcomes, list):
        raise ValueError("outcomes must be a list")
    rubric = payload.get("rubric") or []
    if not isinstance(rubric, list):
        raise ValueError("rubric must be a list")
    marks = payload.get("marks")
    if marks is not None and not isinstance(marks, (int, float)):
        raise ValueError("marks must be numeric or null")
    return payload
