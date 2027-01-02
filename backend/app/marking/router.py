"""Owner: P2 - FastAPI router for submission artifact marking & consistency check.

Route (mounted under /api/v1):
  - POST /api/v1/submissions/{submission_id}/score

Standard error envelope: {"error": {"code": "...", "message": "..."}}
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.marking.schemas import ScoreSubmissionRequest
from app.marking.service import MarkingService, get_marking_service

router = APIRouter(prefix="/api/v1", tags=["marking"])


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


@router.post("/submissions/{submission_id}/score")
def score_submission(
    submission_id: str,
    payload: ScoreSubmissionRequest,
    service: MarkingService = Depends(get_marking_service),
):
    """Score submission artifact with verbatim evidence + second-model check."""
    try:
        result = service.score_submission(submission_id, payload)
        return result.model_dump()
    except ValueError as exc:
        return _error_response(400, "invalid_request", str(exc))
    except Exception as exc:
        return _error_response(500, "marking_failed", str(exc))
