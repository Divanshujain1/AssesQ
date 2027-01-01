"""Owner: P2 - Assessment AI solver, grader, resilience, and report schemas.

COMPATIBILITY WITH P3:
`VulnerabilityReport` mirrors P3's `backend/app/rewrite/schemas.py` field names
verbatim (`source`, `labelled_mock`, `resilience_score`, `vulnerability_band`,
`strongest_solver`, `solver_runs`, `disclaimer`) so P3 can consume P2's report
with zero adapters or renaming.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class QuestionForSolver(BaseModel):
    """STRICT allowlist sent to blind solvers.

    SECURITY BOUNDARY:
    Never add `rubric`, `answer_key`, `reference_solution`, or `hidden_tests`
    fields here. `extra="forbid"` causes Pydantic to reject any caller that
    accidentally leaks grading material into the blind solver!
    """

    model_config = {"extra": "forbid"}

    question_id: str
    question_text: str
    marks: float = Field(gt=0)
    time_minutes: int = Field(default=20, gt=0)
    type: Literal["code", "written", "design"] = "code"

    @field_validator("question_id", "question_text")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("question_id and question_text must not be empty")
        return cleaned


class RubricCriterion(BaseModel):
    criterion: str
    marks: float = Field(gt=0)


class GraderVaultPayload(BaseModel):
    """Private rubric + answer key consumed ONLY by restricted_grader.py."""

    question_id: str
    marks: float = Field(gt=0)
    rubric: list[RubricCriterion] = Field(min_length=1)
    reference_key: str = ""


class SolverOutput(BaseModel):
    """Structured answer returned by a blind solver LLM."""

    answer_text: str
    reasoning_summary: str = ""
    assumptions: list[str] = Field(default_factory=list)


class CriterionGrade(BaseModel):
    criterion: str
    awarded_marks: float = Field(ge=0)
    max_marks: float = Field(gt=0)
    quote: str = ""
    rationale: str = ""


class GraderOutput(BaseModel):
    """Structured grading output returned by the restricted grader LLM."""

    criteria: list[CriterionGrade] = Field(min_length=1)
    overall_comment: str = ""


class SolverRunRecord(BaseModel):
    """Persisted outcome of one (model, repetition) blind-solve + grade cycle."""

    run_id: str
    question_id: str
    model: str
    provider: str
    repetition: int = 1
    prompt_version: str
    status: Literal["ok", "failed"]
    raw_answer: str = ""
    reasoning_summary: str = ""
    awarded_marks: float | None = None
    max_marks: float
    normalized_pct: float | None = None
    criterion_grades: list[CriterionGrade] = Field(default_factory=list)
    grader_comment: str = ""
    grader_model: str | None = None
    grader_status: Literal["ok", "failed", "skipped"] = "skipped"
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    cached: bool = False
    labelled_mock: bool = False
    error: str | None = None


class StrongestSolver(BaseModel):
    model: str
    provider: str
    normalized_pct: float


class ResilienceMetrics(BaseModel):
    """Computed strictly from VALID (status='ok', grader_status='ok') runs."""

    resilience_score: float | None = None  # R = 100 - mean(normalized_pct)
    mean_solver_pct: float | None = None
    strongest_solver: StrongestSolver | None = None
    disagreement_range: float | None = None  # max(pct) - min(pct) across valid runs
    disagreement_stdev: float | None = None
    run_variation: dict[str, float] = Field(default_factory=dict)  # per-model max-min across reps
    vulnerability_band: Literal["high", "medium", "low", "unavailable"] = "unavailable"
    valid_model_count: int = 0
    failed_count: int = 0
    disclaimer: str = (
        "Resilience indicates lower solver performance under tested conditions, "
        "not absolute AI resistance."
    )


class RetestComparison(BaseModel):
    """Before vs after comparison under identical solver/prompt settings."""

    question_id: str
    baseline_resilience: float | None
    rewritten_resilience: float | None
    delta_resilience: float | None  # rewritten - baseline (positive = harder for AI)
    baseline_strongest_pct: float | None
    rewritten_strongest_pct: float | None
    strongest_solver_delta: float | None
    baseline_disagreement: float | None
    rewritten_disagreement: float | None
    disagreement_delta: float | None
    settings_match: bool = True
    flags: list[str] = Field(default_factory=list)


class QuestionReport(BaseModel):
    question_id: str
    question_version: Literal["baseline", "rewritten"] = "baseline"
    metrics: ResilienceMetrics
    solver_runs: list[SolverRunRecord]


class VulnerabilityReport(BaseModel):
    """Assignment-level report returned by GET /api/v1/assignments/{id}/report.

    Top-level fields match P3's `rewrite/schemas.py::VulnerabilityReport` 1:1.
    """

    assignment_id: str
    source: str = "p2_report"
    labelled_mock: bool = False
    prompt_version: str
    models: list[str]
    repetitions: int = 1
    resilience_score: float | None = None
    vulnerability_band: str | None = None
    strongest_solver: dict[str, Any] | None = None
    disagreement_range: float | None = None
    run_variation: dict[str, float] = Field(default_factory=dict)
    valid_model_count: int = 0
    failed_count: int = 0
    solver_runs: list[SolverRunRecord] = Field(default_factory=list)
    questions: list[QuestionReport] = Field(default_factory=list)
    retest_comparisons: list[RetestComparison] = Field(default_factory=list)
    disclaimer: str = (
        "Resilience indicates lower solver performance under tested conditions, "
        "not absolute AI resistance."
    )


class QuestionInputItem(BaseModel):
    """Request item for stress-test API (accepts P3 records_for_solver shape)."""

    question_id: str | None = None
    id: str | None = None
    question_text: str | None = None
    text: str | None = None
    marks: float = Field(gt=0)
    time_minutes: int = Field(default=20, gt=0)
    type: Literal["code", "written", "design"] = "code"
    rubric: list[RubricCriterion] = Field(default_factory=list)
    reference_key: str = ""

    def to_solver_input(self) -> QuestionForSolver:
        qid = (self.question_id or self.id or "").strip()
        qtext = (self.question_text or self.text or "").strip()
        return QuestionForSolver(
            question_id=qid,
            question_text=qtext,
            marks=self.marks,
            time_minutes=self.time_minutes,
            type=self.type,
        )

    def to_vault_payload(self) -> GraderVaultPayload:
        qid = (self.question_id or self.id or "").strip()
        rubric = self.rubric or [
            RubricCriterion(criterion="Correctness, edge cases, and justification", marks=self.marks)
        ]
        return GraderVaultPayload(
            question_id=qid,
            marks=self.marks,
            rubric=rubric,
            reference_key=self.reference_key,
        )


class StressTestRequest(BaseModel):
    questions: list[QuestionInputItem] = Field(min_length=1)
    models: list[str] | None = None
    repetitions: int = Field(default=1, ge=1, le=5)
    prompt_version: str = "v1"
    question_version: Literal["baseline", "rewritten"] = "baseline"
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)


class RetestRequest(BaseModel):
    rewritten_questions: list[QuestionInputItem] = Field(min_length=1)


class StressTestJobResponse(BaseModel):
    job_id: str
    assignment_id: str
    status: Literal["queued", "running", "done", "failed"]
    error: str | None = None
