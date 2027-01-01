"""Owner: P2 - Submission marking orchestration (combines cleanly with P4).

Zero-clash integration rule (from docs/FOLDER_OWNERSHIP.md):
  - P2 produces `artifact_score`, verbatim evidence quotes, injection flags,
    and second-model `consistency_flag`.
  - P4 exposes `compute_competency_score(submission_id)` in `app.viva.competency_scorer`.
  - This service attaches P4's competency score AS A SEPARATE FIELD when
    available, or returns `competency_status="pending_p4"` without failing.
"""

from __future__ import annotations

from typing import Any, Callable

from app.llm.client import LLMClient, get_default_client
from app.marking.consistency_checker import check_consistency
from app.marking.evidence_marker import mark_submission_with_evidence
from app.marking.injection_guard import guard_submission
from app.marking.schemas import CombinedScoreResponse, ScoreSubmissionRequest

CompetencyProvider = Callable[[str], dict[str, Any] | None]


def _default_competency_lookup(submission_id: str) -> dict[str, Any] | None:
    """Lazy hook into P4's competency scorer once merged."""
    try:
        from app.viva.competency_scorer import compute_competency_score
    except Exception:
        return None
    if not callable(compute_competency_score):
        return None
    try:
        return compute_competency_score(submission_id)
    except Exception:
        return None


class MarkingService:
    """Coordinates guard -> evidence marker -> quote verify -> checker -> P4 hook."""

    def __init__(
        self,
        client: LLMClient | None = None,
        competency_provider: CompetencyProvider | None = None,
    ) -> None:
        self.client = client or get_default_client()
        self._competency_provider = competency_provider or _default_competency_lookup

    def score_submission(
        self,
        submission_id: str,
        request: ScoreSubmissionRequest,
    ) -> CombinedScoreResponse:
        # 1. Isolate untrusted student text & detect advisory injection patterns.
        guarded = guard_submission(request.submission_text)

        # 2. Primary rubric grading with verbatim quote verification.
        primary = mark_submission_with_evidence(
            question_id=request.question_id,
            guarded=guarded,
            rubric=request.rubric,
            max_marks=request.marks,
            reference_key=request.reference_key,
            prompt_version=request.prompt_version,
            client=self.client,
        )

        # 3. Independent second-model consistency audit.
        consistency = check_consistency(
            question_id=request.question_id,
            guarded=guarded,
            rubric=request.rubric,
            primary=primary,
            prompt_version=request.prompt_version,
            client=self.client,
        )

        # 4. Separate competency score hook (P4).
        comp_raw = self._competency_provider(submission_id)
        comp_score: float | None = None
        comp_pct: float | None = None
        comp_status = "pending_p4"
        if isinstance(comp_raw, dict) and comp_raw.get("score") is not None:
            comp_score = float(comp_raw["score"])
            comp_pct = (
                float(comp_raw["pct"]) if comp_raw.get("pct") is not None else None
            )
            comp_status = "available"

        # 5. Collect human-in-the-loop review reasons (never accuse cheating).
        review_reasons: list[str] = []
        if primary.status != "ok":
            review_reasons.append("primary_marker_failed")
        if primary.unverified_quote_count > 0:
            review_reasons.append("unverified_evidence_quote")
        if consistency.consistency_flag:
            review_reasons.append("second_model_disagreement_or_failure")
        if guarded.flags:
            review_reasons.append("prompt_injection_pattern_detected")

        artifact_pct = (
            round((primary.total_marks / primary.max_marks) * 100.0, 2)
            if primary.total_marks is not None and primary.max_marks > 0
            else None
        )
        # Deck example: large artifact-vs-competency gap prompts faculty review.
        if artifact_pct is not None and comp_pct is not None and abs(artifact_pct - comp_pct) >= 25.0:
            review_reasons.append("artifact_competency_gap")

        return CombinedScoreResponse(
            submission_id=submission_id,
            question_id=request.question_id,
            status="ok" if primary.status == "ok" else "failed",
            artifact_score=primary.total_marks,
            artifact_max_marks=primary.max_marks,
            artifact_pct=artifact_pct,
            criteria=primary.criteria,
            overall_feedback=primary.overall_feedback,
            marker_model=primary.model,
            marker_status=primary.status,  # type: ignore[arg-type]
            consistency=consistency,
            consistency_flag=consistency.consistency_flag,
            injection_flags=guarded.flags,
            competency_score=comp_score,
            competency_pct=comp_pct,
            competency_status=comp_status,  # type: ignore[arg-type]
            needs_faculty_review=bool(review_reasons),
            review_reasons=review_reasons,
            labelled_mock=primary.labelled_mock or self.client.config.mock_mode,
            error=primary.error,
        )


_DEFAULT_SERVICE: MarkingService | None = None


def get_marking_service() -> MarkingService:
    global _DEFAULT_SERVICE
    if _DEFAULT_SERVICE is None:
        _DEFAULT_SERVICE = MarkingService()
    return _DEFAULT_SERVICE
