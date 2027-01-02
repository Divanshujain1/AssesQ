"""Owner: P2 - Tests for evidence-quoting marking, consistency checker & P4 separation."""

from __future__ import annotations

from pathlib import Path

from app.llm.cache import LLMCache
from app.llm.client import LLMClient
from app.llm.config import LLMConfig
from app.llm.providers.base import RawProviderResponse
from app.llm.telemetry import TelemetryLedger
from app.marking.evidence_marker import verify_quote_in_submission
from app.marking.schemas import ScoreSubmissionRequest
from app.marking.service import MarkingService
from app.solver.schemas import RubricCriterion


def test_verify_quote_in_submission_normalizes_whitespace() -> None:
    raw = "def binary_search(arr, target):\n    lo, hi = 0, len(arr) - 1"
    assert verify_quote_in_submission("lo, hi = 0, len(arr) - 1", raw) is True
    assert verify_quote_in_submission("this line does not exist", raw) is False


def test_marking_flags_hallucinated_quote_and_disagreement(tmp_path: Path) -> None:
    class FakeGemini:
        family = "gemini"

        def generate(self, **kwargs) -> RawProviderResponse:
            return RawProviderResponse(
                text=(
                    '{"criteria":[{"criterion":"Invariant","awarded_marks":9,'
                    '"max_marks":10,"verbatim_quote":"nonexistent hallucinated quote",'
                    '"rationale":"looks right"}],"overall_feedback":"good"}'
                )
            )

    class FakeOpenAI:
        family = "openai"

        def generate(self, **kwargs) -> RawProviderResponse:
            return RawProviderResponse(
                text=(
                    '{"independent_total_marks":5,"max_marks":10,'
                    '"agrees_with_primary":false,"issues":["unsupported quote"],'
                    '"audit_note":"major disagreement"}'
                )
            )

    cfg = LLMConfig(
        mock_mode=False,
        marker_model="gemini-2.5-flash",
        checker_model="gpt-4.1-mini",
        cache_dir=str(tmp_path / "cache"),
    )
    client = LLMClient(
        config=cfg,
        cache=LLMCache(enabled=False),
        telemetry=TelemetryLedger(),
        adapters={"gemini": FakeGemini(), "openai": FakeOpenAI()},
    )
    service = MarkingService(client=client, competency_provider=lambda _sid: None)
    res = service.score_submission(
        "sub-1",
        ScoreSubmissionRequest(
            question_id="q1",
            submission_text="def solve(): return 1",
            marks=10,
            rubric=[RubricCriterion(criterion="Invariant", marks=10)],
        ),
    )

    assert res.status == "ok"
    assert res.criteria[0].quote_verified is False
    assert res.consistency_flag is True
    assert res.needs_faculty_review is True
    assert "unverified_evidence_quote" in res.review_reasons
    assert "second_model_disagreement_or_failure" in res.review_reasons
    assert res.competency_score is None
    assert res.competency_status == "pending_p4"


def test_artifact_and_competency_scores_stay_separate_and_flag_large_gap(tmp_path: Path) -> None:
    cfg = LLMConfig(mock_mode=True, cache_dir=str(tmp_path / "cache"))
    client = LLMClient(
        config=cfg,
        cache=LLMCache(enabled=False),
        telemetry=TelemetryLedger(),
    )
    service = MarkingService(
        client=client,
        # Simulate P4 returning low viva/transfer competency (deck Student B example!).
        competency_provider=lambda _sid: {"score": 3.8, "pct": 38.0},
    )
    res = service.score_submission(
        "sub-student-b",
        ScoreSubmissionRequest(
            question_id="q1",
            submission_text=(
                "We maintain invariant lo < hi with monotonic API calls, handle empty input "
                "and duplicate boundaries, and verify time complexity O(log n) with edge tests."
            ),
            marks=10,
            rubric=[
                RubricCriterion(criterion="Invariant and monotonic logic", marks=5),
                RubricCriterion(criterion="Edge cases and complexity", marks=5),
            ],
        ),
    )

    assert res.status == "ok"
    assert res.artifact_score is not None and res.artifact_score > 0.0
    assert res.competency_score == 3.8
    assert res.competency_pct == 38.0
    assert res.competency_status == "available"
    assert all(c.quote_verified for c in res.criteria)
    # Gap >= 25% triggers human review — never misconduct claim.
    if res.artifact_pct is not None and abs(res.artifact_pct - 38.0) >= 25.0:
        assert "artifact_competency_gap" in res.review_reasons
        assert res.needs_faculty_review is True
