"""Local job queue with a Redis-compatible seam for staging."""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable

from app.db.session import get_db

Handler = Callable[[dict[str, Any]], Any]
_handlers: dict[str, Handler] = {}
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="assessiq-worker")


def register_handler(job_type: str, handler: Handler) -> None:
    _handlers[job_type] = handler


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def enqueue(job_type: str, payload: dict[str, Any], actor_id: str | None = None, course_id: str | None = None) -> str:
    job_id = f"job-{uuid.uuid4().hex[:12]}"
    record = {"job_id": job_id, "job_type": job_type, "payload": payload, "actor_id": actor_id,
              "course_id": course_id, "status": "queued", "created_at": _now(), "updated_at": _now(),
              "result": None, "error": None}
    get_db().jobs[job_id] = record
    _executor.submit(_run, job_id)
    return job_id


def _run(job_id: str) -> None:
    db = get_db()
    record = db.jobs.get(job_id)
    if not record: return
    with db.lock:
        record["status"], record["updated_at"] = "running", _now()
    try:
        handler = _handlers.get(record["job_type"])
        if handler is None:
            raise RuntimeError(f"No worker handler registered for '{record['job_type']}'.")
        result = handler(record["payload"])
        with db.lock:
            record["status"], record["result"], record["updated_at"] = "done", result, _now()
    except Exception as exc:
        with db.lock:
            record["status"], record["error"], record["updated_at"] = "failed", str(exc), _now()


def get_job(job_id: str) -> dict[str, Any] | None:
    return get_db().jobs.get(job_id)


def job_status(job_id: str) -> dict[str, Any] | None:
    record = get_job(job_id)
    if not record: return None
    return {k: record.get(k) for k in ("job_id", "job_type", "status", "result", "error", "created_at", "updated_at")}


def get_status(job_id: str) -> dict[str, Any] | None:
    """Compatibility name used by P3-style queue consumers."""
    return job_status(job_id)
