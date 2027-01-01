"""Owner: P3 - Rewrite request/proposal schemas with Pydantic validation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

QuestionType = Literal["code", "written", "design"]
AiPolicy = Literal["prohibit", "assisted", "native"]
RewriteStrategy = Literal[
    "application",
    "scenario",
    "debugging",
    "constraint",
    "comparative",
    "explanation",
    "code_modification",
]
ProposalStatus = Literal["proposed", "needs_review", "stale", "approved", "rejected"]
ActorRole = Literal["faculty", "agent", "system"]


class Citation(BaseModel):
    chunk_id: str
    source: str
    page: int | None = None
    text: str = ""


class SolverRunSummary(BaseModel):
    model: str
    status: str
    normalized_pct: float | None = None


class VulnerabilityReport(BaseModel):
    """Consumed P2 report. P3 never computes or fabricates resilience scores."""

    source: str
    labelled_mock: bool = False
    resilience_score: float | None = None
    vulnerability_band: str | None = None
    strongest_solver: dict[str, Any] | None = None
    solver_runs: list[SolverRunSummary] = Field(default_factory=list)
    disclaimer: str = (
        "Vulnerability figures are consumed from P2 or an explicitly labelled mock report."
    )


class RewriteRequest(BaseModel):
    question_id: str
    revision: int = 1
    original_text: str
    marks: float
    time_minutes: int | None = None
    question_type: QuestionType
    outcomes: list[str] = Field(default_factory=list)
    rubric: list[dict[str, Any]] = Field(default_factory=list)
    ai_policy: AiPolicy = "prohibit"
    course_id: str
    institution_id: str
    assignment_id: str | None = None
    parent_id: str | None = None
    children_ids: list[str] = Field(default_factory=list)
    or_group: str | None = None
    or_sibling_ids: list[str] = Field(default_factory=list)
    allow_type_change: bool = False
    vulnerability_report: VulnerabilityReport | None = None
    actor_id: str = "faculty"
    actor_role: ActorRole = "faculty"

    @field_validator("original_text", "question_id", "course_id", "institution_id")
    @classmethod
    def _required(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("required rewrite field is empty")
        return cleaned


class RewriteLLMOutput(BaseModel):
    rewritten_text: str
    strategy: RewriteStrategy
    reason: str
    citation_chunk_ids: list[str] = Field(default_factory=list)
    preserved_marks: float
    preserved_outcomes: list[str] = Field(default_factory=list)
    preserved_type: QuestionType
    difficulty_uncertain: bool = True
    semantic_equivalence_claimed: bool = False


class RewriteProposal(BaseModel):
    proposal_id: str
    question_id: str
    revision: int
    original_text: str
    rewritten_text: str
    strategy: RewriteStrategy
    reason: str
    marks: float
    time_minutes: int | None = None
    outcomes: list[str]
    question_type: QuestionType
    citations: list[Citation]
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    rewrite_version: int
    status: ProposalStatus
    model: str
    prompt_version: str
    llm_execution: Literal["p2", "mock"]
    source_fingerprint: str
    parent_id: str | None = None
    or_group: str | None = None
    or_sibling_ids: list[str] = Field(default_factory=list)
    vulnerability_report: VulnerabilityReport
    approved_by: str | None = None
    course_id: str
    institution_id: str

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump()
