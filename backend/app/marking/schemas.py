"""Owner: P2 - Schemas for evidence-based submission marking and consistency checks.

DESIGN INVARIANT (TechFiesta'27 pitch deck, slide 2 & slide 5):
  - Artifact score (P2) and Competency score (P4) are ALWAYS stored and
    returned as SEPARATE fields — never blended into a single opaque number.
  - A gap or disagreement flags `needs_faculty_review=True`; it NEVER claims
    cheating or academic misconduct.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.solver.schemas import RubricCriterion


class InjectionFlag(BaseModel):
    """Advisory finding when untrusted student text matches an injection pattern."""

    pattern_id: str
    severity: Literal["low", "medium", "high"]
    matched_excerpt: str
    note: str = "Advisory only — student submission is treated as untrusted data; not a misconduct finding."


class GuardedSubmission(BaseModel):
    """Sanitized & nonce-wrapped submission safe to embed inside LLM prompts."""

    nonce: str
    tag_name: str
    raw_text: str
    wrapped_text: str
    flags: list[InjectionFlag] = Field(default_factory=list)


class EvidenceCriterionMark(BaseModel):
    """One rubric criterion mark backed by a verbatim quote from the submission."""

    criterion: str
    awarded_marks: float = Field(ge=0)
    max_marks: float = Field(gt=0)
    verbatim_quote: str = ""
    quote_verified: bool = False
    rationale: str = ""


class PrimaryMarkOutput(BaseModel):
    """Structured JSON returned by the primary evidence-quoting grader LLM."""

    criteria: list[EvidenceCriterionMark] = Field(min_length=1)
    overall_feedback: str = ""


class ConsistencyOutput(BaseModel):
    """Structured JSON returned by the independent second-model family checker."""

    independent_total_marks: float = Field(ge=0)
    max_marks: float = Field(gt=0)
    agrees_with_primary: bool
    issues: list[str] = Field(default_factory=list)
    audit_note: str = ""


class ConsistencyVerdict(BaseModel):
    """Normalized consistency check comparing primary marker vs second model."""

    status: Literal["ok", "failed", "skipped"]
    checker_model: str
    checker_family: str
    primary_family: str
    independent_family_verified: bool
    primary_total_marks: float | None = None
    checker_total_marks: float | None = None
    max_marks: float
    diff_pct: float | None = None
    threshold_pct: float
    agrees_with_primary: bool | None = None
    consistency_flag: bool = False  # True => disagree, failed, or unverified quote
    issues: list[str] = Field(default_factory=list)
    audit_note: str = ""
    error: str | None = None


class ScoreSubmissionRequest(BaseModel):
    """Request body for POST /api/v1/submissions/{id}/score."""

    question_id: str
    submission_text: str = Field(min_length=1)
    marks: float = Field(gt=0)
    rubric: list[RubricCriterion] = Field(min_length=1)
    reference_key: str = ""
    prompt_version: str = "v1"


class CombinedScoreResponse(BaseModel):
    """Final response returning artifact score (P2) and competency score (P4) separately."""

    submission_id: str
    question_id: str
    status: Literal["ok", "failed"]
    # Artifact score (P2): code/report quality against rubric.
    artifact_score: float | None = None
    artifact_max_marks: float
    artifact_pct: float | None = None
    criteria: list[EvidenceCriterionMark] = Field(default_factory=list)
    overall_feedback: str = ""
    marker_model: str | None = None
    marker_status: Literal["ok", "failed"] = "failed"
    # Second-model consistency audit (P2).
    consistency: ConsistencyVerdict | None = None
    consistency_flag: bool = False
    # Prompt-injection advisory flags (P2).
    injection_flags: list[InjectionFlag] = Field(default_factory=list)
    # Competency score (P4): kept strictly separate; None until P4 connects.
    competency_score: float | None = None
    competency_pct: float | None = None
    competency_status: Literal["available", "pending_p4"] = "pending_p4"
    # Human-in-the-loop gate.
    needs_faculty_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    labelled_mock: bool = False
    error: str | None = None
