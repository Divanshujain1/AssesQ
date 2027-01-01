"""Owner: P3 - CLI entry point for the standalone acceptance runner."""

from __future__ import annotations

import json
import sys

from tests.p3.acceptance.runner import RESULTS_DIR, run_acceptance


def main() -> int:
    payload = run_acceptance()
    print(json.dumps({
        "duration_s": payload["duration_s"],
        "results": str(RESULTS_DIR / "acceptance_results.json"),
        "rag_modes": {
            mode: {
                "recall_at_k": payload["rag"]["modes"][mode]["recall_at_k"],
                "precision_at_k": payload["rag"]["modes"][mode]["precision_at_k"],
                "mrr": payload["rag"]["modes"][mode]["mrr"],
            }
            for mode in payload["rag"]["modes"]
        },
        "rag_corrected_modes": {
            mode: {
                "recall_at_k": payload["rag_corrected"]["modes"][mode]["recall_at_k"],
                "precision_at_k": payload["rag_corrected"]["modes"][mode]["precision_at_k"],
                "mrr": payload["rag_corrected"]["modes"][mode]["mrr"],
                "unsupported_abstained": payload["rag_corrected"]["modes"][mode]["unsupported_abstained"],
                "false_abstentions": payload["rag_corrected"]["modes"][mode]["false_abstentions"],
            }
            for mode in payload["rag_corrected"]["modes"]
        },
        "rag_paraphrase_modes": {
            mode: {
                "supported_recall_at_k": payload["rag_paraphrase"]["modes"][mode]["supported_recall_at_k"],
                "false_abstentions": payload["rag_paraphrase"]["modes"][mode]["false_abstentions"],
            }
            for mode in payload["rag_paraphrase"]["modes"]
        },
        "rag_independent_holdout_modes": {
            mode: {
                "supported_recall_at_k": payload["rag_independent_holdout"]["modes"][mode]["supported_recall_at_k"],
                "unsupported_detection": payload["rag_independent_holdout"]["modes"][mode]["unsupported_detection"],
                "false_abstentions": payload["rag_independent_holdout"]["modes"][mode]["false_abstentions"],
            }
            for mode in payload["rag_independent_holdout"]["modes"]
        },
        "question_f1": {
            course_id: payload["questions"]["papers"][course_id]["f1"]
            for course_id in payload["questions"]["papers"]
        },
        "analytics_mismatches": len(payload["analytics"]["mismatches"]),
        "rewrite_failures": payload["rewrite_variants"]["failures"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
