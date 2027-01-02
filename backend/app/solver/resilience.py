"""Owner: P2 - Resilience score & multi-model uncertainty metrics.

FORMULA (TechFiesta'27 pitch deck, slide 3):
    R = 100 - mean(normalized solver marks %)

Illustrative examples from the deck:
  - Solver marks [90, 80, 70] -> mean 80 -> R = 20 (highly vulnerable to AI)
  - Solver marks [60, 50, 40] -> mean 50 -> R = 50 (more resilient)

WHY WE ALSO REPORT STRONGEST SOLVER + DISAGREEMENT + RUN VARIATION:
Mean alone can hide danger! If scores are [100, 20, 20], mean is 46.7 (R=53.3),
yet ONE strong model completely solved the question (strongest_solver = 100%).
And if a solver failed/timed out, it is EXCLUDED from the mean and counted in
`failed_count` — never falsely scored as 0%.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Iterable, Literal

from app.solver.schemas import ResilienceMetrics, SolverRunRecord, StrongestSolver

RESILIENCE_DISCLAIMER = (
    "Resilience indicates lower solver performance under tested conditions, "
    "not absolute AI resistance."
)


def classify_vulnerability(
    resilience_score: float | None,
    strongest_pct: float | None,
) -> Literal["high", "medium", "low", "unavailable"]:
    """Map resilience + strongest solver score to an advisory risk band.

    Note: A question is marked 'high' vulnerability if EITHER R < 35 OR any
    single solver family achieved >= 85% (conservative engineering rule).
    """
    if resilience_score is None:
        return "unavailable"
    if resilience_score < 35.0 or (strongest_pct is not None and strongest_pct >= 85.0):
        return "high"
    if resilience_score < 60.0 or (strongest_pct is not None and strongest_pct >= 65.0):
        return "medium"
    return "low"


def compute_resilience(runs: Iterable[SolverRunRecord]) -> ResilienceMetrics:
    """Compute R, strongest solver, disagreement, and per-model run variation."""
    all_runs = list(runs)
    # Filter to ONLY runs where BOTH solving AND grading succeeded.
    # Beginner mistake: treating a timeout/error as 0 marks makes the question look
    # artificially "hard for AI" when really the API just had a network hiccup!
    valid = [
        r
        for r in all_runs
        if r.status == "ok" and r.grader_status == "ok" and r.normalized_pct is not None
    ]
    failed_count = sum(
        1 for r in all_runs if r.status == "failed" or r.grader_status == "failed"
    )

    if not valid:
        return ResilienceMetrics(
            resilience_score=None,
            mean_solver_pct=None,
            strongest_solver=None,
            disagreement_range=None,
            disagreement_stdev=None,
            run_variation={},
            vulnerability_band="unavailable",
            valid_model_count=0,
            failed_count=failed_count,
            disclaimer=RESILIENCE_DISCLAIMER,
        )

    # Core formula: if AI averages 80%, R = 100 - 80 = 20 (easy for AI -> weak question).
    # If AI averages 40%, R = 100 - 40 = 60 (harder for AI -> more resilient question).
    pcts = [float(r.normalized_pct) for r in valid if r.normalized_pct is not None]
    mean_pct = round(statistics.fmean(pcts), 2)
    resilience = round(max(0.0, min(100.0, 100.0 - mean_pct)), 2)

    # Strongest solver catches danger hidden by the mean (e.g. [100, 20, 20]).
    best_run = max(valid, key=lambda r: float(r.normalized_pct or 0.0))
    strongest = StrongestSolver(
        model=best_run.model,
        provider=best_run.provider,
        normalized_pct=round(float(best_run.normalized_pct or 0.0), 2),
    )

    # Disagreement measures how much DIFFERENT AI families differed from each other.
    # High disagreement tells faculty "models are unsure — inspect this question carefully."
    disagreement_range = round(max(pcts) - min(pcts), 2)
    disagreement_stdev = round(statistics.pstdev(pcts), 2) if len(pcts) > 1 else 0.0

    # Spread across repeated runs of the same model (only meaningful when rep >= 2).
    per_model: dict[str, list[float]] = defaultdict(list)
    for r in valid:
        per_model[r.model].append(float(r.normalized_pct or 0.0))
    run_variation = {
        model: round(max(vals) - min(vals), 2)
        for model, vals in per_model.items()
        if len(vals) > 1
    }

    band = classify_vulnerability(resilience, strongest.normalized_pct)
    distinct_models = len({r.model for r in valid})

    return ResilienceMetrics(
        resilience_score=resilience,
        mean_solver_pct=mean_pct,
        strongest_solver=strongest,
        disagreement_range=disagreement_range,
        disagreement_stdev=disagreement_stdev,
        run_variation=run_variation,
        vulnerability_band=band,
        valid_model_count=distinct_models,
        failed_count=failed_count,
        disclaimer=RESILIENCE_DISCLAIMER,
    )


def compute_batch_summary(items: Iterable[ResilienceMetrics]) -> dict[str, object]:
    """Aggregate resilience across a full question set (for dashboards & evals)."""
    all_items = list(items)
    rs = [m.resilience_score for m in all_items if m.resilience_score is not None]
    if not rs:
        return {
            "question_count": len(all_items),
            "scored_count": 0,
            "mean_resilience": None,
            "median_resilience": None,
            "min_resilience": None,
            "max_resilience": None,
            "high_vulnerability_count": 0,
            "total_failed_runs": sum(m.failed_count for m in all_items),
            "disclaimer": RESILIENCE_DISCLAIMER,
        }
    return {
        "question_count": len(all_items),
        "scored_count": len(rs),
        "mean_resilience": round(statistics.fmean(rs), 2),
        "median_resilience": round(statistics.median(rs), 2),
        "min_resilience": round(min(rs), 2),
        "max_resilience": round(max(rs), 2),
        "high_vulnerability_count": sum(1 for m in all_items if m.vulnerability_band == "high"),
        "total_failed_runs": sum(m.failed_count for m in all_items),
        "disclaimer": RESILIENCE_DISCLAIMER,
    }
