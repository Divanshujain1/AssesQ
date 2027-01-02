"""Owner: P2 - Tests proving blind solver never receives rubric, key, or vault access."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.llm.cache import LLMCache
from app.llm.client import LLMClient
from app.llm.config import LLMConfig
from app.llm.providers.base import RawProviderResponse
from app.llm.telemetry import TelemetryLedger
from app.solver.blind_solver import run_blind_solver_panel, sanitize_question_for_solver
from app.solver.restricted_grader import grade_solver_runs
from app.solver.schemas import GraderVaultPayload, QuestionForSolver, RubricCriterion


def test_blind_solver_module_never_imports_vault() -> None:
    path = Path(__file__).resolve().parents[2] / "app" / "solver" / "blind_solver.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert "vault" not in alias.name.lower()
        elif isinstance(node, ast.ImportFrom):
            assert "vault" not in (node.module or "").lower()


def test_blind_solver_rejects_forbidden_grading_fields() -> None:
    with pytest.raises(ValueError, match="forbidden grading field"):
        sanitize_question_for_solver(
            {
                "question_id": "q1",
                "question_text": "Implement binary search",
                "marks": 10,
                "rubric": [{"criterion": "Correctness", "marks": 10}],
            }
        )

    with pytest.raises(ValidationError):
        QuestionForSolver.model_validate(
            {
                "question_id": "q1",
                "question_text": "Implement binary search",
                "marks": 10,
                "answer_key": "SECRET_KEY_123",
            }
        )


def test_blind_solver_prompt_excludes_secret_key_and_runs_multiple_families(tmp_path: Path) -> None:
    captured_prompts: list[str] = []

    class CapturingAdapter:
        def __init__(self, family: str) -> None:
            self.family = family

        def generate(self, **kwargs) -> RawProviderResponse:
            captured_prompts.append(kwargs["prompt"])
            return RawProviderResponse(
                text='{"answer_text":"mid = lo + (hi - lo)//2","reasoning_summary":"invariant","assumptions":[]}',
                input_tokens=20,
                output_tokens=20,
            )

    cfg = LLMConfig(
        mock_mode=False,
        solver_models=("gemini-2.5-flash", "gpt-4.1-mini"),
        grader_model="gemini-2.5-flash",
        cache_dir=str(tmp_path / "cache"),
    )
    client = LLMClient(
        config=cfg,
        cache=LLMCache(cache_dir=tmp_path / "cache", enabled=False),
        telemetry=TelemetryLedger(),
        adapters={
            "gemini": CapturingAdapter("gemini"),
            "openai": CapturingAdapter("openai"),
        },
    )

    runs = run_blind_solver_panel(
        {
            "question_id": "q-bs",
            "question_text": "Find first failed build using a monotonic API.",
            "marks": 10,
            "time_minutes": 20,
            "type": "code",
        },
        client=client,
    )
    assert len(runs) == 2
    assert {r.provider for r in runs} == {"gemini", "openai"}
    assert all(r.status == "ok" and r.grader_status == "skipped" for r in runs)
    assert all("SECRET_VAULT_KEY" not in p for p in captured_prompts)
    assert all("do not have access to any rubric" in p.lower() for p in captured_prompts)
    assert all("private rubric" not in p.lower() for p in captured_prompts)


def test_failed_solver_run_is_skipped_by_restricted_grader(tmp_path: Path) -> None:
    class FailingOpenAI:
        family = "openai"

        def generate(self, **kwargs):
            raise RuntimeError("503 service unavailable")

    class OkGemini:
        family = "gemini"

        def generate(self, **kwargs):
            if "Private Rubric" in kwargs["prompt"]:
                return RawProviderResponse(
                    text='{"criteria":[{"criterion":"Correctness","awarded_marks":8,"max_marks":10,"quote":"binary search","rationale":"good"}],"overall_comment":"solid"}'
                )
            return RawProviderResponse(
                text='{"answer_text":"Use binary search invariant.","reasoning_summary":"O(log n)","assumptions":[]}'
            )

    cfg = LLMConfig(
        mock_mode=False,
        solver_models=("gemini-2.5-flash", "gpt-4.1-mini"),
        grader_model="gemini-2.5-flash",
        max_retries=0,
        cache_dir=str(tmp_path / "cache"),
    )
    client = LLMClient(
        config=cfg,
        cache=LLMCache(enabled=False),
        telemetry=TelemetryLedger(),
        adapters={"gemini": OkGemini(), "openai": FailingOpenAI()},
    )
    blind_runs = run_blind_solver_panel(
        QuestionForSolver(question_id="q1", question_text="Binary search.", marks=10),
        client=client,
    )
    vault = GraderVaultPayload(
        question_id="q1",
        marks=10,
        rubric=[RubricCriterion(criterion="Correctness", marks=10)],
        reference_key="SECRET_VAULT_KEY",
    )
    graded = grade_solver_runs(blind_runs, vault_payload=vault, client=client)

    ok_run = next(r for r in graded if r.provider == "gemini")
    failed_run = next(r for r in graded if r.provider == "openai")
    assert ok_run.grader_status == "ok" and ok_run.normalized_pct == 80.0
    assert failed_run.status == "failed"
    assert failed_run.grader_status == "skipped"
    assert failed_run.normalized_pct is None  # NEVER 0!
