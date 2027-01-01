"""Owner: P3 - Lightweight CO, PO, PSO, evidence, and gap-report schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.rewrite.schemas import Citation

MappingStatus = Literal["suggested", "confirmed", "rejected"]
EvidenceStatus = Literal["final", "unreviewed", "invalid"]
TargetKind = Literal["PO", "PSO"]
AttainmentBand = Literal["weak", "strong", "meets", "unavailable"]
CoverageStatus = Literal["complete", "partial", "unavailable"]


class CourseOutcome(BaseModel):
    co_id: str
    description: str
    approved: bool = True

    @field_validator("co_id", "description")
    @classmethod
    def _required(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("course outcome fields cannot be empty")
        return cleaned


class QuestionRef(BaseModel):
    question_id: str
    text: str
    marks: float | None = None
    outcomes: list[str] = Field(default_factory=list)
    or_group: str | None = None
    optional: bool = False
    rubric: list[dict[str, Any]] = Field(default_factory=list)
    course_id: str
    institution_id: str


class MappingSuggestion(BaseModel):
    question_id: str
    course_id: str
    institution_id: str
    suggested_cos: list[str]
    confirmed_cos: list[str] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    status: MappingStatus = "suggested"
    mapping_version: int = 1
    llm_execution: Literal["p2", "mock"] = "mock"
    confirmed_by: str | None = None


class ProgramMapEntry(BaseModel):
    co_id: str
    target_id: str
    target_kind: TargetKind
    strength: float | None = None
    weight: float | None = None


class ProgramMappingSet(BaseModel):
    course_id: str
    institution_id: str
    version: int
    source: str = "institution"
    approved: bool = True
    entries: list[ProgramMapEntry]


class EvidenceRecord(BaseModel):
    evidence_id: str
    student_id: str
    course_id: str
    institution_id: str
    question_id: str
    rubric_criterion: str | None = None
    artifact_score: float | None = None
    competency_score: float | None = None
    max_score: float = 1.0
    status: EvidenceStatus = "final"
    faculty_approved: bool = True
    source: str = "fixture"
    labelled_fixture: bool = True


class AttainmentRow(BaseModel):
    outcome_id: str
    kind: Literal["CO", "PO", "PSO"]
    artifact_attainment: float | None = None
    competency_attainment: float | None = None
    student_count: int = 0
    artifact_denominator: int = 0
    competency_denominator: int = 0
    missing_artifact_count: int = 0
    missing_competency_count: int = 0
    band: AttainmentBand = "unavailable"
    coverage: float | None = None
    mapped_question_count: int = 0
    available_cos: list[str] = Field(default_factory=list)
    missing_cos: list[str] = Field(default_factory=list)
    mapped_weight: float | None = None
    available_weight: float | None = None
    mapped_weight_coverage: float | None = None
    coverage_status: CoverageStatus | None = None


class GapReport(BaseModel):
    course_id: str
    institution_id: str
    labelled_fixture: bool = True
    analytics_kind: str = "indicative_academic_analytics"
    disclaimer: str = (
        "Indicative class-gap analytics for faculty review. "
        "These figures are not an NBA or NAAC compliance determination "
        "and require institutional validation."
    )
    formulas: dict[str, str]
    assumptions: list[str]
    thresholds: dict[str, float]
    mapping_version: int | None = None
    student_count: int = 0
    co_attainment: list[AttainmentRow] = Field(default_factory=list)
    po_attainment: list[AttainmentRow] = Field(default_factory=list)
    pso_attainment: list[AttainmentRow] = Field(default_factory=list)
    weak_cos: list[str] = Field(default_factory=list)
    strong_cos: list[str] = Field(default_factory=list)
    coverage: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    excluded_evidence: dict[str, int] = Field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump()
