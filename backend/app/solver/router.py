"""Owner: P2 - FastAPI router for solver stress-test, re-test, and report APIs.

Routes (mounted under /api/v1):
  - POST /api/v1/assignments/{assignment_id}/stress-test
  - GET  /api/v1/assignments/{assignment_id}/report
  - POST /api/v1/assignments/{assignment_id}/retest

All errors follow docs/CONTRACTS.md envelope:
    {"error": {"code": "...", "message": "..."}}
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from app.solver.schemas import RetestRequest, StressTestRequest
from app.solver.service import SolverNotFoundError, SolverService, get_solver_service

router = APIRouter(prefix="/api/v1", tags=["solver"])


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


@router.post("/assignments/{assignment_id}/stress-test", status_code=status.HTTP_202_ACCEPTED)
def trigger_stress_test(
    assignment_id: str,
    payload: StressTestRequest,
    service: SolverService = Depends(get_solver_service),
):
    """Run blind multi-LLM stress-test + restricted grading and return job_id."""
    try:
        job = service.enqueue_stress_test(assignment_id, payload)
        return job.model_dump()
    except ValueError as exc:
        return _error_response(400, "invalid_request", str(exc))
    except Exception as exc:
        return _error_response(500, "stress_test_failed", str(exc))


@router.get("/assignments/{assignment_id}/report")
def get_vulnerability_report(
    assignment_id: str,
    service: SolverService = Depends(get_solver_service),
):
    """Return resilience score, strongest solver, disagreement, and solver runs."""
    try:
        return service.get_report(assignment_id).model_dump()
    except SolverNotFoundError as exc:
        return _error_response(404, "report_not_found", str(exc))
    except Exception as exc:
        return _error_response(500, "report_error", str(exc))


@router.post("/assignments/{assignment_id}/retest")
def trigger_retest(
    assignment_id: str,
    payload: RetestRequest,
    service: SolverService = Depends(get_solver_service),
):
    """Re-test rewritten questions using identical baseline solver settings."""
    try:
        report = service.run_retest(assignment_id, payload.rewritten_questions)
        return report.model_dump()
    except SolverNotFoundError as exc:
        return _error_response(404, "baseline_not_found", str(exc))
    except ValueError as exc:
        return _error_response(400, "invalid_request", str(exc))
    except Exception as exc:
        return _error_response(500, "retest_failed", str(exc))
