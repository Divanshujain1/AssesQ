"""Owner: P3 - Call P4 sandbox.run for reference solutions. Never execute code on the host."""

from __future__ import annotations

from typing import Any, Callable

_RUNNER: Callable[..., Any] | None = None
_LAST_EXECUTION = "mock"
_LAST_CALL: dict[str, Any] | None = None


class LabelledMockSandbox:
    """Interface double used when P4 is unavailable. Does not execute code."""

    labelled_mock = True

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __call__(self, code: str, language: str, tests: list[dict[str, Any]]) -> dict[str, Any]:
        self.calls.append({"code": code, "language": language, "tests": list(tests)})
        return {
            "labelled_mock": True,
            "results": [{"status": "pending", "output": None} for _ in tests],
        }


_MOCK_SANDBOX = LabelledMockSandbox()


def set_sandbox_runner(runner: Callable[..., Any] | None) -> None:
    global _RUNNER
    _RUNNER = runner


def last_sandbox_execution() -> str:
    return _LAST_EXECUTION


def last_sandbox_call() -> dict[str, Any] | None:
    return dict(_LAST_CALL) if _LAST_CALL else None


def reset_sandbox_bridge() -> None:
    global _RUNNER, _LAST_EXECUTION, _LAST_CALL, _MOCK_SANDBOX
    _RUNNER = None
    _LAST_EXECUTION = "mock"
    _LAST_CALL = None
    _MOCK_SANDBOX = LabelledMockSandbox()


def _load_p4_runner() -> Callable[..., Any] | None:
    if _RUNNER is not None:
        return _RUNNER
    try:
        from app.sandbox.runner import run
    except Exception:
        return None
    return run if callable(run) else None


def _invoke_runner(runner: Callable[..., Any], code: str, language: str, tests: list[dict[str, Any]]) -> Any:
    try:
        return runner(code, language, tests)
    except TypeError:
        return runner(code=code, language=language, tests=tests)


def verify_expected_outputs(
    *,
    reference_solution: str | None,
    language: str,
    inputs: list[Any],
) -> dict[str, Any]:
    """Ask P4 to run the trusted reference solution. Host execution is forbidden."""
    global _LAST_EXECUTION, _LAST_CALL
    tests = [{"input": item, "expected": None} for item in inputs]
    _LAST_CALL = {
        "code": reference_solution,
        "language": language,
        "tests": tests,
        "host_execution": False,
    }
    if not reference_solution or not inputs:
        _LAST_EXECUTION = "not_applicable"
        return {
            "status": "pending",
            "execution": "not_applicable",
            "labelled_mock": True,
            "cases": [],
            "message": "No reference solution or inputs were provided; expected outputs were not invented.",
        }

    runner = _load_p4_runner()
    labelled_mock = runner is None or bool(getattr(runner, "labelled_mock", False))
    if runner is None:
        runner = _MOCK_SANDBOX
        labelled_mock = True

    _LAST_EXECUTION = "mock" if labelled_mock else "p4"
    try:
        raw = _invoke_runner(runner, reference_solution, language, tests)
    except Exception as exc:
        return {
            "status": "failed",
            "execution": _LAST_EXECUTION,
            "labelled_mock": labelled_mock,
            "cases": [],
            "message": f"Sandbox verification failed: {exc}",
        }

    results = raw.get("results") if isinstance(raw, dict) else raw
    if not isinstance(results, list):
        results = []

    cases = []
    for index, item in enumerate(inputs):
        row = results[index] if index < len(results) else {}
        if not isinstance(row, dict):
            row = {"output": row}
        output = row.get("output", row.get("expected_output", row.get("stdout")))
        failed = row.get("status") in {"failed", "error", "timeout"}
        if labelled_mock:
            cases.append({"input": item, "expected_output": None, "status": "pending"})
            continue
        status = "verified" if output is not None and not failed else "failed"
        cases.append({"input": item, "expected_output": output, "status": status})

    if labelled_mock:
        return {
            "status": "pending",
            "execution": "mock",
            "labelled_mock": True,
            "cases": cases,
            "message": (
                "P4 sandbox.run is unavailable or a labelled mock was used. "
                "The sandbox interface was exercised; expected-output verification remains pending. "
                "Generated code was not executed on the host. LLM outputs were not trusted."
            ),
        }

    overall = "verified" if cases and all(case["status"] == "verified" for case in cases) else "failed"
    return {
        "status": overall,
        "execution": "p4",
        "labelled_mock": False,
        "cases": cases,
        "message": "Expected outputs were taken from sandbox execution of the trusted reference solution.",
    }
