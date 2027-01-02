"""Owner: P3 - Routes: POST /questions/{id}/rewrite, POST /questions/{id}/variants."""

from __future__ import annotations

from app.rewrite.errors import RewriteError
from app.rewrite.service import get_rewrite_service
from app.rewrite.variant_service import get_variant_service

try:
    from fastapi import APIRouter, Body, HTTPException
except Exception:  # pragma: no cover
    router = None
else:
    router = APIRouter(tags=["rewrite"])

    @router.post("/questions/{question_id}/rewrite")
    def rewrite_question(question_id: str, body: dict = Body(...)):
        payload = dict(body)
        payload["question_id"] = question_id
        try:
            proposal = get_rewrite_service().propose(payload)
        except RewriteError as exc:
            raise HTTPException(status_code=400, detail=exc.as_envelope()) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail={"error": {"code": "invalid_request", "message": str(exc)}},
            ) from exc
        return {"job_id": proposal.proposal_id, "proposal": proposal.as_dict()}

    @router.post("/questions/{question_id}/variants")
    def generate_variants(question_id: str, body: dict = Body(...)):
        payload = dict(body)
        payload["question_id"] = question_id
        try:
            batch = get_variant_service().generate(payload)
        except RewriteError as exc:
            raise HTTPException(status_code=400, detail=exc.as_envelope()) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail={"error": {"code": "invalid_request", "message": str(exc)}},
            ) from exc
        return {"job_id": batch.batch_id, "batch": batch.as_dict()}
