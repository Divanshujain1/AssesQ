"""Owner: P3 - Route: GET /api/v1/courses/{id}/gaps.

FastAPI is provided by P1; GapService.course_gaps is the integration surface
until app.main mounts this router. Faculty authorization remains P1-owned.
"""

from __future__ import annotations

from app.rag.access import RagPrincipal
from app.rewrite.gap_service import get_gap_service
from app.rewrite.outcome_errors import OutcomeError

try:
    from fastapi import APIRouter, HTTPException, Query
except Exception:  # pragma: no cover - FastAPI is a P1 dependency
    router = None
else:
    router = APIRouter(tags=["rag"])

    @router.get("/courses/{course_id}/gaps")
    def course_gaps(
        course_id: str,
        institution_id: str = Query(...),
        actor_id: str = Query("faculty"),
        actor_role: str = Query("faculty"),
        weak_threshold: float = Query(0.6),
        strong_threshold: float = Query(0.75),
    ):
        principal = RagPrincipal(
            user_id=actor_id,
            role=actor_role,
            institution_id=institution_id,
            course_ids=(course_id,),
        )
        try:
            report = get_gap_service().course_gaps(
                course_id=course_id,
                institution_id=institution_id,
                actor_id=actor_id,
                actor_role=actor_role,
                principal=principal,
                weak_threshold=weak_threshold,
                strong_threshold=strong_threshold,
            )
        except OutcomeError as exc:
            raise HTTPException(status_code=400, detail=exc.as_envelope()) from exc
        return report.as_dict()
