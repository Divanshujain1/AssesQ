"""Owner: P2 - Compares P2 evidence marker + second-model check vs blind teacher marks.

Usage (from repo root):
    PYTHONPATH=backend python eval/scripts/compare_teacher_ai.py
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
from app.marking.schemas import ScoreSubmissionRequest  # noqa: E402
from app.marking.service import MarkingService  # noqa: E402
from app.solver.schemas import RubricCriterion  # noqa: E402


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 2:
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs) ** 0.5
    dy = sum((y - my) ** 2 for y in ys) ** 0.5
    if dx == 0 or dy == 0:
        return None
    return round(num / (dx * dy), 4)


def main() -> None:
    dataset_path = ROOT / "eval" / "datasets" / "teacher_ai_sample.json"
    out_path = ROOT / "eval" / "results" / "teacher_ai_comparison.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = json.loads(dataset_path.read_text(encoding="utf-8"))
    cfg = load_llm_config()
    ledger = TelemetryLedger()
    client = LLMClient(config=cfg, cache=LLMCache(enabled=False), telemetry=ledger)
    service = MarkingService(client=client, competency_provider=lambda _sid: None)

    details = []
    teacher_pcts: list[float] = []
    ai_pcts: list[float] = []
    abs_errors: list[float] = []
    unverified_quotes = 0
    flagged_disagreements = 0

    for row in rows:
        res = service.score_submission(
            row["submission_id"],
            ScoreSubmissionRequest(
                question_id=row["question_id"],
                submission_text=row["submission_text"],
                marks=row["marks"],
                rubric=[RubricCriterion(**r) for r in row["rubric"]],
            ),
        )
        t_pct = float(row["teacher_pct"])
        a_pct = float(res.artifact_pct) if res.artifact_pct is not None else 0.0
        err = round(abs(a_pct - t_pct), 2)
        teacher_pcts.append(t_pct)
        ai_pcts.append(a_pct)
        abs_errors.append(err)
        unverified_quotes += sum(1 for c in res.criteria if not c.quote_verified)
        if res.consistency_flag:
            flagged_disagreements += 1
        details.append(
            {
                "submission_id": row["submission_id"],
                "question_id": row["question_id"],
                "teacher_pct": t_pct,
                "ai_artifact_pct": a_pct,
                "abs_error_pct": err,
                "consistency_flag": res.consistency_flag,
                "all_quotes_verified": all(c.quote_verified for c in res.criteria),
            }
        )

    summary = {
        "mode": "MOCK" if cfg.mock_mode else "LIVE",
        "sample_count": len(rows),
        "mae_pct": round(statistics.fmean(abs_errors), 2) if abs_errors else None,
        "max_abs_error_pct": round(max(abs_errors), 2) if abs_errors else None,
        "pearson_r": _pearson(teacher_pcts, ai_pcts),
        "unverified_quotes": unverified_quotes,
        "flagged_disagreements": flagged_disagreements,
        "telemetry": ledger.summary(),
        "details": details,
    }
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({summary['mode']} mode, n={len(rows)})")
    print(
        f"MAE={summary['mae_pct']}% | Pearson r={summary['pearson_r']} | "
        f"unverified_quotes={unverified_quotes} | flagged={flagged_disagreements}"
    )


if __name__ == "__main__":
    main()
