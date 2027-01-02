"""Owner: P2 - Solver service orchestrating stress tests, re-tests, and reports.

Coordinates:
  1. `blind_solver.run_blind_solver_panel` (question text ONLY — zero rubric/key)
  2. `restricted_grader.grade_solver_runs` (private rubric + vault key)
  3. `resilience.compute_resilience` (R = 100 - mean %, strongest solver, spread)
  4. `retest.compare_baseline_and_rewrite` (identical settings check + delta)
  5. `LocalSolverStore` (swappable for P1 Postgres tables on integration)
"""

from __future__ import annotations

import uuid
from typing import Any

from app.llm.client import LLMClient, get_default_client
from app.solver.blind_solver import run_blind_solver_panel
from app.solver.resilience import RESILIENCE_DISCLAIMER, compute_resilience
from app.solver.restricted_grader import grade_solver_runs
from app.solver.retest import compare_baseline_and_rewrite
from app.solver.schemas import (
    QuestionInputItem,
    QuestionReport,
    RetestComparison,
    SolverRunRecord,
    StressTestJobResponse,
    StressTestRequest,
    VulnerabilityReport,
)
from app.solver.store import LocalSolverStore


class SolverNotFoundError(LookupError):
    """Raised when no stress-test report exists for an assignment yet."""


class SolverService:
    """High-level orchestration layer for P2 stress-testing & re-testing."""

    def __init__(
        self,
        client: LLMClient | None = None,
        store: LocalSolverStore | None = None,
    ) -> None:
        self.client = client or get_default_client()
        self.store = store or LocalSolverStore(self.client.config.solver_data_dir)

    def run_stress_test(
        self,
        assignment_id: str,
        request: StressTestRequest,
    ) -> VulnerabilityReport:
        """Execute blind solve -> restricted grade -> resilience report synchronously."""
        models = list(request.models or self.client.config.solver_models)
        question_reports: list[QuestionReport] = []
        all_runs: list[SolverRunRecord] = []

        for item in request.questions:
            solver_input = item.to_solver_input()
            vault_payload = item.to_vault_payload()

            # Stage 1: blind solve (zero rubric / key).
            blind_runs = run_blind_solver_panel(
                solver_input,
                models=models,
                repetitions=request.repetitions,
                prompt_version=request.prompt_version,
                temperature=request.temperature,
                client=self.client,
            )
            # Stage 2: restricted grade (rubric + vault key).
            graded_runs = grade_solver_runs(
                blind_runs,
                vault_payload=vault_payload,
                grader_model=self.client.config.grader_model,
                prompt_version=request.prompt_version,
                client=self.client,
            )
            # Stage 3: resilience metrics over valid runs only.
            metrics = compute_resilience(graded_runs)
            question_reports.append(
                QuestionReport(
                    question_id=solver_input.question_id,
                    question_version=request.question_version,
                    metrics=metrics,
                    solver_runs=graded_runs,
                )
            )
            all_runs.extend(graded_runs)

        aggregate = compute_resilience(all_runs)
        is_mock = any(r.labelled_mock for r in all_runs) or self.client.config.mock_mode
        strongest_dict = (
            aggregate.strongest_solver.model_dump() if aggregate.strongest_solver else None
        )

        report = VulnerabilityReport(
            assignment_id=assignment_id,
            source="p2_mock_report" if is_mock else "p2_report",
            labelled_mock=is_mock,
            prompt_version=request.prompt_version,
            models=models,
            repetitions=request.repetitions,
            resilience_score=aggregate.resilience_score,
            vulnerability_band=aggregate.vulnerability_band,
            strongest_solver=strongest_dict,
            disagreement_range=aggregate.disagreement_range,
            run_variation=aggregate.run_variation,
            valid_model_count=aggregate.valid_model_count,
            failed_count=aggregate.failed_count,
            solver_runs=all_runs,
            questions=question_reports,
            retest_comparisons=[],
            disclaimer=RESILIENCE_DISCLAIMER,
        )
        self.store.save_report(assignment_id, report)
        return report

    def enqueue_stress_test(
        self,
        assignment_id: str,
        request: StressTestRequest,
    ) -> StressTestJobResponse:
        """Create a job record and run locally (swap for P1 Redis worker on integration)."""
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        self.store.save_job(job_id, {"job_id": job_id, "assignment_id": assignment_id, "status": "running"})
        try:
            self.run_stress_test(assignment_id, request)
            self.store.save_job(job_id, {"job_id": job_id, "assignment_id": assignment_id, "status": "done"})
            return StressTestJobResponse(job_id=job_id, assignment_id=assignment_id, status="done")
        except Exception as exc:
            self.store.save_job(
                job_id,
                {"job_id": job_id, "assignment_id": assignment_id, "status": "failed", "error": str(exc)},
            )
            return StressTestJobResponse(
                job_id=job_id,
                assignment_id=assignment_id,
                status="failed",
                error=str(exc),
            )

    def run_retest(
        self,
        assignment_id: str,
        rewritten_questions: list[QuestionInputItem],
    ) -> VulnerabilityReport:
        """Re-test rewritten questions using the EXACT baseline solver settings."""
        baseline = self.store.get_report(assignment_id)
        if baseline is None:
            raise SolverNotFoundError(
                f"No baseline stress-test report found for assignment '{assignment_id}'."
            )

        baseline_by_qid = {q.question_id: q.metrics for q in baseline.questions}
        new_q_reports: list[QuestionReport] = []
        new_runs: list[SolverRunRecord] = []
        comparisons: list[RetestComparison] = []

        for item in rewritten_questions:
            solver_input = item.to_solver_input()
            vault_payload = item.to_vault_payload()

            # Reuse baseline models, prompt version, and repetitions verbatim.
            blind_runs = run_blind_solver_panel(
                solver_input,
                models=baseline.models,
                repetitions=baseline.repetitions,
                prompt_version=baseline.prompt_version,
                temperature=0.0,
                client=self.client,
            )
            graded_runs = grade_solver_runs(
                blind_runs,
                vault_payload=vault_payload,
                grader_model=self.client.config.grader_model,
                prompt_version=baseline.prompt_version,
                client=self.client,
            )
            new_metrics = compute_resilience(graded_runs)
            new_q_reports.append(
                QuestionReport(
                    question_id=solver_input.question_id,
                    question_version="rewritten",
                    metrics=new_metrics,
                    solver_runs=graded_runs,
                )
            )
            new_runs.extend(graded_runs)

            base_metrics = baseline_by_qid.get(solver_input.question_id)
            if base_metrics is not None:
                comparisons.append(
                    compare_baseline_and_rewrite(
                        solver_input.question_id,
                        base_metrics,
                        new_metrics,
                        settings_match=True,
                    )
                )

        aggregate = compute_resilience(new_runs)
        updated = baseline.model_copy(
            update={
                "resilience_score": aggregate.resilience_score,
                "vulnerability_band": aggregate.vulnerability_band,
                "strongest_solver": (
                    aggregate.strongest_solver.model_dump() if aggregate.strongest_solver else None
                ),
                "disagreement_range": aggregate.disagreement_range,
                "run_variation": aggregate.run_variation,
                "valid_model_count": aggregate.valid_model_count,
                "failed_count": aggregate.failed_count,
                "solver_runs": [*baseline.solver_runs, *new_runs],
                "questions": [*baseline.questions, *new_q_reports],
                "retest_comparisons": [*baseline.retest_comparisons, *comparisons],
            }
        )
        self.store.save_report(assignment_id, updated)
        return updated

    def get_report(self, assignment_id: str) -> VulnerabilityReport:
        report = self.store.get_report(assignment_id)
        if report is None:
            raise SolverNotFoundError(
                f"No stress-test report found for assignment '{assignment_id}'."
            )
        return report

    def handle_worker_job(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Worker entrypoint callable by P1's `app/core/worker.py`."""
        assignment_id = str(payload["assignment_id"])
        req = StressTestRequest.model_validate(payload["request"])
        report = self.run_stress_test(assignment_id, req)
        return {"assignment_id": assignment_id, "resilience_score": report.resilience_score}


_DEFAULT_SERVICE: SolverService | None = None


def get_solver_service() -> SolverService:
    global _DEFAULT_SERVICE
    if _DEFAULT_SERVICE is None:
        _DEFAULT_SERVICE = SolverService()
    return _DEFAULT_SERVICE
