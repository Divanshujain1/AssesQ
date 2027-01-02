from tests.p3.acceptance.runner import RESULTS_DIR, run_acceptance
import json
import sys


def main() -> int:
    payload = run_acceptance()
    print(json.dumps({"duration_s": payload["duration_s"], "results": str(RESULTS_DIR / "acceptance_results.json")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
