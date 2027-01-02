"""Liveness and job polling endpoints."""

from fastapi import APIRouter, Depends
from app.auth.dependencies import get_current_user
from app.auth.schemas import User
from app.core.errors import AppError
from app.core.queue import job_status

router = APIRouter(tags=["core"])


@router.get("/health")
def health():
    return {"status": "ok", "database": "local", "redis": "configured" if __import__("app.core.config", fromlist=["settings"]).settings.redis_url else "local"}


@router.get("/api/v1/jobs/{job_id}")
def get_job(job_id: str, user: User = Depends(get_current_user)):
    record = job_status(job_id)
    if record is None:
        raise AppError("job_not_found", "Job was not found.", 404)
    raw = __import__("app.core.queue", fromlist=["get_job"]).get_job(job_id)
    if raw.get("actor_id") not in (None, user.id) and user.role != "faculty":
        raise AppError("forbidden", "You may not inspect another user's job.", 403)
    return record
