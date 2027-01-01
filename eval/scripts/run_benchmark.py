"""Owner: P2 - Runs the 35-question DSA before/after stress-test benchmark.

Usage (from repo root):
    PYTHONPATH=backend python eval/scripts/run_benchmark.py

By default runs in LLM_MOCK=true mode and labels every output artifact clearly
as `mock` so offline verification is NEVER confused with live API benchmarks.
To run live against configured provider keys, set LLM_MOCK=false and supply
GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY in your environment.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.llm.cache import LLMCache  # noqa: E402
from app.llm.client import LLMClient  # noqa: E402
from app.llm.config import load_llm_config  # noqa: E402
from app.llm.telemetry import TelemetryLedger  # noqa: E402
from app.solver.schemas import QuestionInputItem, RubricCriterion, StressTestRequest  # noqa: E402
from app.solver.service import SolverService  # noqa: E402
from app.solver.store import LocalSolverStore  # noqa: E402


def main() -> None:
    dataset_path = ROOT / "eval" / "datasets" / "dsa_questions_sample.json"
    out_path = ROOT / "eval" / "results" / "benchmark_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    items = json.loads(dataset_path.read_text(encoding="utf-8"))
    cfg = load_llm_config()
    ledger = TelemetryLedger()
    client = LLMClient(
        config=cfg,
        cache=LLMCache(enabled=False),  # Fresh benchmark timings & counts.
        telemetry=ledger,
    )
    service = SolverService(
        client=client,
        store=LocalSolverStore(ROOT / "eval" / "results" / ".tmp_solver"),
    )

    baseline_items = [
        QuestionInputItem(
            id=q["id"],
            text=q["baseline_text"],
            marks=q["marks"],
            time_minutes=q["time_minutes"],
            type=q["type"],
            rubric=[RubricCriterion(**r) for r in q["rubric"]],
            reference_key=q.get("reference_key", ""),
        )
        for q in items
    ]
    rewritten_items = [
        QuestionInputItem(
            id=q["id"],
            text=q["rewritten_text"],
            marks=q["marks"],
            time_minutes=q["time_minutes"],
            type=q["type"],
            rubric=[RubricCriterion(**r) for r in q["rubric"]],
            reference_key=q.get("reference_key", ""),
        )
        for q in items
    ]

    service.run_stress_test(
        "eval-dsa-35",
        StressTestRequest(questions=baseline_items, repetitions=1, prompt_version="v1"),
    )
    report = service.run_retest("eval-dsa-35", rewritten_items)

    base_rs = [
        c.baseline_resilience for c in report.retest_comparisons if c.baseline_resilience is not None
    ]
    new_rs = [
        c.rewritten_resilience for c in report.retest_comparisons if c.rewritten_resilience is not None
    ]
    deltas = [c.delta_resilience for c in report.retest_comparisons if c.delta_resilience is not None]
    improved_count = sum(1 for d in deltas if d > 0)
    non_improved = [
        c.question_id for c in report.retest_comparisons if c.delta_resilience is not None and c.delta_resilience <= 0
    ]

    summary = {
        "mode": "MOCK" if cfg.mock_mode else "LIVE",
        "dataset_count": len(items),
        "models": report.models,
        "grader_model": cfg.grader_model,
        "prompt_version": report.prompt_version,
        "baseline_mean_R": round(statistics.fmean(base_rs), 2) if base_rs else None,
        "baseline_median_R": round(statistics.median(base_rs), 2) if base_rs else None,
        "rewritten_mean_R": round(statistics.fmean(new_rs), 2) if new_rs else None,
        "rewritten_median_R": round(statistics.median(new_rs), 2) if new_rs else None,
        "mean_delta_R": round(statistics.fmean(deltas), 2) if deltas else None,
        "improved_questions": improved_count,
        "non_improved_questions": non_improved,
        "failed_runs": report.failed_count,
        "telemetry": ledger.summary(),
        "disclaimer": report.disclaimer,
        "per_question": [c.model_dump() for c in report.retest_comparisons],
    }

    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({summary['mode']} mode, n={summary['dataset_count']})")
    print(
        f"Baseline mean R={summary['baseline_mean_R']} -> Rewritten mean R={summary['rewritten_mean_R']} "
        f"(delta={summary['mean_delta_R']}, improved={improved_count}/{len(items)})"
    )
    print(f"Telemetry: {summary['telemetry']}")


if __name__ == "__main__":
    main()
