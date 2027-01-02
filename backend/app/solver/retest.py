"""Owner: P2 - Before/after comparison when re-testing rewritten questions.

SCIENTIFIC RULE (Study Note):
To prove a rewrite actually improved resilience rather than just getting lucky
with a weaker model, the re-test MUST use the EXACT same solver models,
prompt version, repetitions, and temperature as the baseline stress test.
"""

from __future__ import annotations

from app.solver.schemas import ResilienceMetrics, RetestComparison


def compare_baseline_and_rewrite(
    question_id: str,
    baseline: ResilienceMetrics,
    rewritten: ResilienceMetrics,
    *,
    settings_match: bool = True,
) -> RetestComparison:
    """Compute delta metrics and advisory flags comparing baseline vs rewrite."""
    flags: list[str] = []
    if not settings_match:
        flags.append("settings_mismatch_review_required")

    delta_r: float | None = None
    if baseline.resilience_score is not None and rewritten.resilience_score is not None:
        delta_r = round(rewritten.resilience_score - baseline.resilience_score, 2)
        if delta_r <= 0:
            flags.append("no_resilience_improvement")

    base_strong = baseline.strongest_solver.normalized_pct if baseline.strongest_solver else None
    new_strong = rewritten.strongest_solver.normalized_pct if rewritten.strongest_solver else None
    strong_delta = (
        round(new_strong - base_strong, 2)
        if base_strong is not None and new_strong is not None
        else None
    )
    if new_strong is not None and new_strong >= 85.0:
        flags.append("strongest_solver_still_high")

    dis_delta = (
        round(rewritten.disagreement_range - baseline.disagreement_range, 2)
        if baseline.disagreement_range is not None and rewritten.disagreement_range is not None
        else None
    )
    if rewritten.disagreement_range is not None and rewritten.disagreement_range >= 30.0:
        flags.append("high_solver_disagreement")

    if baseline.resilience_score is None or rewritten.resilience_score is None:
        flags.append("incomplete_valid_runs")

    return RetestComparison(
        question_id=question_id,
        baseline_resilience=baseline.resilience_score,
        rewritten_resilience=rewritten.resilience_score,
        delta_resilience=delta_r,
        baseline_strongest_pct=base_strong,
        rewritten_strongest_pct=new_strong,
        strongest_solver_delta=strong_delta,
        baseline_disagreement=baseline.disagreement_range,
        rewritten_disagreement=rewritten.disagreement_range,
        disagreement_delta=dis_delta,
        settings_match=settings_match,
        flags=flags,
    )
