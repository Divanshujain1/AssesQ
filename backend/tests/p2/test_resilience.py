"""Owner: P2 - Unit tests for resilience math, edge cases, and before/after re-test."""

from __future__ import annotations

from app.solver.resilience import compute_resilience
from app.solver.retest import compare_baseline_and_rewrite
from app.solver.schemas import SolverRunRecord


def _run(
    model: str,
    pct: float | None,
    *,
    provider: str = "gemini",
    status: str = "ok",
    grader_status: str = "ok",
    rep: int = 1,
) -> SolverRunRecord:
    return SolverRunRecord(
        run_id=f"{model}-{rep}-{pct}",
        question_id="q1",
        model=model,
        provider=provider,
        repetition=rep,
        prompt_version="v1#test",
        status=status,  # type: ignore[arg-type]
        max_marks=10.0,
        normalized_pct=pct,
        grader_status=grader_status,  # type: ignore[arg-type]
    )


def test_deck_resilience_examples() -> None:
    # Deck slide 3: 90, 80, 70 -> mean 80 -> R = 20
    low_res = compute_resilience(
        [_run("gemini", 90), _run("openai", 80, provider="openai"), _run("claude", 70, provider="anthropic")]
    )
    assert low_res.mean_solver_pct == 80.0
    assert low_res.resilience_score == 20.0
    assert low_res.strongest_solver is not None and low_res.strongest_solver.normalized_pct == 90.0
    assert low_res.disagreement_range == 20.0
    assert low_res.vulnerability_band == "high"

    # Deck slide 3: 60, 50, 40 -> mean 50 -> R = 50
    mid_res = compute_resilience(
        [_run("gemini", 60), _run("openai", 50, provider="openai"), _run("claude", 40, provider="anthropic")]
    )
    assert mid_res.mean_solver_pct == 50.0
    assert mid_res.resilience_score == 50.0
    assert mid_res.vulnerability_band == "medium"


def test_strongest_solver_flags_high_risk_even_when_mean_is_low() -> None:
    metrics = compute_resilience(
        [_run("gemini", 100), _run("openai", 20, provider="openai"), _run("claude", 20, provider="anthropic")]
    )
    assert metrics.resilience_score == 53.33
    assert metrics.strongest_solver is not None and metrics.strongest_solver.normalized_pct == 100.0
    assert metrics.disagreement_range == 80.0
    assert metrics.vulnerability_band == "high"


def test_failed_runs_excluded_from_mean_and_counted() -> None:
    metrics = compute_resilience(
        [
            _run("gemini", 80),
            _run("openai", None, provider="openai", status="failed", grader_status="skipped"),
        ]
    )
    assert metrics.mean_solver_pct == 80.0
    assert metrics.resilience_score == 20.0
    assert metrics.valid_model_count == 1
    assert metrics.failed_count == 1


def test_all_failed_returns_unavailable_never_100() -> None:
    metrics = compute_resilience(
        [
            _run("gemini", None, status="failed", grader_status="skipped"),
            _run("openai", None, provider="openai", status="failed", grader_status="skipped"),
        ]
    )
    assert metrics.resilience_score is None
    assert metrics.vulnerability_band == "unavailable"
    assert metrics.failed_count == 2


def test_run_variation_tracks_repeated_runs_per_model() -> None:
    metrics = compute_resilience(
        [
            _run("gemini", 70, rep=1),
            _run("gemini", 85, rep=2),
            _run("openai", 60, provider="openai", rep=1),
            _run("openai", 64, provider="openai", rep=2),
        ]
    )
    assert metrics.run_variation == {"gemini": 15.0, "openai": 4.0}
    assert metrics.valid_model_count == 2


def test_retest_comparison_computes_deltas_and_flags() -> None:
    base = compute_resilience([_run("gemini", 90), _run("openai", 80, provider="openai")])
    improved = compute_resilience([_run("gemini", 55), _run("openai", 45, provider="openai")])
    comp = compare_baseline_and_rewrite("q1", base, improved, settings_match=True)

    assert comp.baseline_resilience == 15.0
    assert comp.rewritten_resilience == 50.0
    assert comp.delta_resilience == 35.0
    assert comp.strongest_solver_delta == -35.0
    assert "no_resilience_improvement" not in comp.flags
