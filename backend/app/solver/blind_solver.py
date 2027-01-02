"""Owner: P2 - Blind multi-LLM solver panel (STRICTLY NO key or rubric access).

SECURITY INVARIANT (Enforced by tests/p2/test_blind_solver.py):
  - This module MUST NEVER import `app.db.vault`.
  - Inputs are strictly validated through `QuestionForSolver(extra="forbid")`.
  - If any caller passes forbidden fields (`rubric`, `answer_key`, `reference_key`,
    `hidden_tests`), Pydantic raises a ValidationError immediately.
  - Failed model calls are returned with status="failed" — NEVER converted to 0.
"""

from __future__ import annotations

import uuid
from typing import Any, Iterable

from app.llm.client import LLMClient, get_default_client
from app.llm.config import infer_provider_family
from app.llm.prompts.registry import load_prompt
from app.solver.schemas import QuestionForSolver, SolverOutput, SolverRunRecord

FORBIDDEN_INPUT_KEYS = frozenset(
    {"rubric", "answer_key", "reference_key", "reference_solution", "hidden_tests"}
)


def sanitize_question_for_solver(raw: QuestionForSolver | dict[str, Any]) -> QuestionForSolver:
    """Validate and enforce the blind solver input allowlist."""
    if isinstance(raw, QuestionForSolver):
        return raw
    present_forbidden = FORBIDDEN_INPUT_KEYS.intersection(raw.keys())
    if present_forbidden:
        raise ValueError(
            f"Blind solver rejected forbidden grading field(s): {sorted(present_forbidden)}"
        )
    return QuestionForSolver.model_validate(raw)


def run_blind_solver_panel(
    question: QuestionForSolver | dict[str, Any],
    *,
    models: Iterable[str] | None = None,
    repetitions: int = 1,
    prompt_version: str = "v1",
    temperature: float = 0.0,
    client: LLMClient | None = None,
) -> list[SolverRunRecord]:
    """Run 2-3 independent LLM families blind on a single question.

    Returns one `SolverRunRecord` per (model, repetition) with `grader_status="skipped"`.
    Grading happens strictly afterwards inside `restricted_grader.py`.
    """
    safe_q = sanitize_question_for_solver(question)
    llm = client or get_default_client()
    chosen_models = list(models) if models is not None else list(llm.config.solver_models)
    if not chosen_models:
        raise ValueError("At least one solver model must be configured.")

    prompt_tpl = load_prompt("solver", version=prompt_version)
    rendered_prompt = prompt_tpl.render(
        question_id=safe_q.question_id,
        question_type=safe_q.type,
        marks=safe_q.marks,
        time_minutes=safe_q.time_minutes,
        question_text=safe_q.question_text,
    )

    records: list[SolverRunRecord] = []
    for rep in range(1, max(1, repetitions) + 1):
        for model_name in chosen_models:
            result = llm.complete(
                model=model_name,
                prompt=rendered_prompt,
                schema=SolverOutput,
                prompt_version=prompt_tpl.version_tag,
                system=(
                    "Solve the engineering question independently using only the text given. "
                    "Return strict JSON matching the requested schema."
                ),
                temperature=temperature,
            )
            family = infer_provider_family(model_name)
            run_id = f"run-{uuid.uuid4().hex[:10]}"

            if result.status == "ok" and result.data is not None:
                output: SolverOutput = result.data
                records.append(
                    SolverRunRecord(
                        run_id=run_id,
                        question_id=safe_q.question_id,
                        model=result.model,
                        provider=result.provider or family,
                        repetition=rep,
                        prompt_version=prompt_tpl.version_tag,
                        status="ok",
                        raw_answer=output.answer_text,
                        reasoning_summary=output.reasoning_summary,
                        max_marks=safe_q.marks,
                        grader_status="skipped",
                        input_tokens=result.input_tokens,
                        output_tokens=result.output_tokens,
                        latency_ms=result.latency_ms,
                        cost_usd=result.cost_usd,
                        cached=result.cached,
                        labelled_mock=result.labelled_mock,
                    )
                )
            else:
                records.append(
                    SolverRunRecord(
                        run_id=run_id,
                        question_id=safe_q.question_id,
                        model=result.model,
                        provider=result.provider or family,
                        repetition=rep,
                        prompt_version=prompt_tpl.version_tag,
                        status="failed",
                        raw_answer="",
                        max_marks=safe_q.marks,
                        grader_status="skipped",
                        input_tokens=result.input_tokens,
                        output_tokens=result.output_tokens,
                        latency_ms=result.latency_ms,
                        cost_usd=result.cost_usd,
                        cached=result.cached,
                        labelled_mock=result.labelled_mock,
                        error=result.error or "solver_failed",
                    )
                )
    return records
