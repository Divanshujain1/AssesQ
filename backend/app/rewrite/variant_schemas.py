"""Owner: P3 - Variant request and proposal schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.rewrite.schemas import AiPolicy, Citation, QuestionType

VariantStrategy = Literal[
    "parameter",
    "dataset",
    "scenario",
    "boundary",
    "constraint",
    "context",
]
VariantStatus = Literal["needs_review", "stale", "approved", "rejected"]
VerificationStatus = Literal["verified", "pending", "failed", "not_applicable"]
SourceKind = Literal["original", "rewrite"]
LlmExecution = Literal["p2", "mock", "deterministic"]
SandboxExecution = Literal["p4", "mock", "not_applicable"]


class VariantCase(BaseModel):
    input: Any
    expected_output: Any | None = None
    visibility: Literal["public_sample", "hidden"] = "hidden"


class VariantRequest(BaseModel):
    question_id: str
    revision: int = 1
    source_kind: SourceKind = "original"
    source_status: str
    source_fingerprint: str
    current_fingerprint: str
    text: str
    marks: float
    time_minutes: int | None = None
    question_type: QuestionType
    outcomes: list[str] = Field(default_factory=list)
    rubric: list[dict[str, Any]] = Field(default_factory=list)
    ai_policy: AiPolicy = "prohibit"
    complexity: str | None = None
    course_id: str
    institution_id: str
    parent_id: str | None = None
    children_ids: list[str] = Field(default_factory=list)
    or_group: str | None = None
    or_sibling_ids: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    count: int = 3
    seed: int = 1
    rewrite_proposal_id: str | None = None
    reference_solution: str | None = None
    language: str = "python"
    actor_id: str = "faculty"
    actor_role: str = "faculty"

    @field_validator(
        "question_id",
        "text",
        "course_id",
        "institution_id",
        "source_fingerprint",
        "current_fingerprint",
        "source_status",
    )
    @classmethod
    def _required(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("required variant field is empty")
        return cleaned

    @field_validator("count")
    @classmethod
    def _count(cls, value: int) -> int:
        if value < 1 or value > 8:
            raise ValueError("variant count must be between 1 and 8")
        return value


class VariantRecord(BaseModel):
    variant_id: str
    question_id: str
    revision: int
    variant_version: int
    text: str
    strategy: VariantStrategy
    marks: float
    time_minutes: int | None = None
    outcomes: list[str]
    question_type: QuestionType
    rubric: list[dict[str, Any]]
    ai_policy: AiPolicy = "prohibit"
    complexity: str | None = None
    citations: list[Citation]
    inputs: list[Any] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    status: VariantStatus = "needs_review"
    parent_id: str | None = None
    children_ids: list[str] = Field(default_factory=list)
    or_group: str | None = None
    or_sibling_ids: list[str] = Field(default_factory=list)
    source_kind: SourceKind
    source_fingerprint: str
    rewrite_proposal_id: str | None = None
    seed: int
    llm_execution: LlmExecution
    sandbox_execution: SandboxExecution
    verification_status: VerificationStatus
    model: str
    prompt_version: str

    def student_record(self) -> dict[str, Any]:
        return {
            "variant_id": self.variant_id,
            "question_id": self.question_id,
            "text": self.text,
            "marks": self.marks,
            "time_minutes": self.time_minutes,
            "outcomes": self.outcomes,
            "type": self.question_type,
            "rubric": self.rubric,
            "ai_policy": self.ai_policy,
            "citations": [
                {"chunk_id": c.chunk_id, "source": c.source, "page": c.page} for c in self.citations
            ],
        }

    def retest_payload(self) -> dict[str, Any]:
        return {
            "id": self.variant_id,
            "question_text": self.text,
            "marks": self.marks,
            "time_minutes": self.time_minutes,
            "type": self.question_type,
            "outcomes": self.outcomes,
        }


class VariantBatch(BaseModel):
    batch_id: str
    question_id: str
    revision: int
    source_kind: SourceKind
    source_fingerprint: str
    variants: list[VariantRecord]
    rejected: list[dict[str, Any]] = Field(default_factory=list)
    status: VariantStatus = "needs_review"
    approved_by: str | None = None
    original_text: str = ""
    rewrite_proposal_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump()
