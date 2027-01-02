"""Owner: P3 - Local storage/job adapters matching P1's future helper signatures.

P1 still owns `app.core.storage.upload_file` and `app.core.queue.enqueue`.
These adapters keep ingestion runnable from fixtures until that infrastructure lands.
"""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Any, Callable, Protocol

from app.ingest.config import ingest_root, sync_jobs_enabled
from app.ingest.errors import IngestError


class DocumentStorage(Protocol):
    def upload_file(self, bucket: str, key: str, data: bytes, content_type: str) -> str: ...
    def download_file(self, storage_ref: str) -> bytes: ...
    def delete_file(self, storage_ref: str) -> None: ...
    def local_path(self, storage_ref: str) -> Path: ...


class JobQueue(Protocol):
    def enqueue(self, job_type: str, payload: dict, actor_id: str, course_id: str) -> str: ...
    def update_status(
        self,
        job_id: str,
        status: str,
        *,
        result_ref: str | None = None,
        error: str | None = None,
    ) -> None: ...
    def get_status(self, job_id: str) -> dict[str, Any]: ...


class LocalFileStorage:
    """Filesystem stand-in for P1 `storage.upload_file(bucket, key, data, content_type)`."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else ingest_root() / "objects"
        self.root.mkdir(parents=True, exist_ok=True)

    def upload_file(self, bucket: str, key: str, data: bytes, content_type: str) -> str:
        safe_bucket = bucket.replace("..", "").strip("/ ") or "documents"
        safe_key = "/".join(part for part in Path(key).parts if part not in {"..", "."})
        path = self.root / safe_bucket / safe_key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        meta = path.with_suffix(path.suffix + ".meta.json")
        meta.write_text(json.dumps({"content_type": content_type, "bucket": safe_bucket, "key": safe_key}))
        return f"local://{safe_bucket}/{safe_key}"

    def _resolve(self, storage_ref: str) -> Path:
        if not storage_ref.startswith("local://"):
            raise IngestError("storage_error", f"Unknown storage ref {storage_ref!r}.")
        relative = storage_ref[len("local://") :]
        path = (self.root / relative).resolve()
        if self.root.resolve() not in path.parents and path != self.root.resolve():
            raise IngestError("storage_error", "Refusing to read a path outside local ingest storage.")
        return path

    def download_file(self, storage_ref: str) -> bytes:
        path = self._resolve(storage_ref)
        if not path.is_file():
            raise IngestError("storage_error", f"Stored object {storage_ref} was not found.")
        return path.read_bytes()

    def delete_file(self, storage_ref: str) -> None:
        path = self._resolve(storage_ref)
        if path.is_file():
            path.unlink()
        meta = path.with_suffix(path.suffix + ".meta.json")
        if meta.is_file():
            meta.unlink()

    def local_path(self, storage_ref: str) -> Path:
        return self._resolve(storage_ref)


class LocalJobQueue:
    """In-process stand-in for P1 `queue.enqueue(job_type, payload, actor_id, course_id)`."""

    def __init__(self, *, sync: bool | None = None) -> None:
        self.sync = sync_jobs_enabled() if sync is None else sync
        self._jobs: dict[str, dict[str, Any]] = {}
        self._handler: Callable[[str, dict[str, Any]], None] | None = None
        self._lock = threading.Lock()
        self._root = ingest_root()
        self._root.mkdir(parents=True, exist_ok=True)
        self._path = self._root / "jobs.json"
        self._load()

    def set_handler(self, handler: Callable[[str, dict[str, Any]], None]) -> None:
        self._handler = handler

    def enqueue(self, job_type: str, payload: dict, actor_id: str, course_id: str) -> str:
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        record = {
            "job_id": job_id,
            "job_type": job_type,
            "payload": payload,
            "actor_id": actor_id,
            "course_id": course_id,
            "status": "queued",
            "result_ref": None,
            "error": None,
        }
        with self._lock:
            self._jobs[job_id] = record
            self._dump()
        if self.sync and self._handler is not None:
            self._handler(job_id, payload)
        return job_id

    def update_status(
        self,
        job_id: str,
        status: str,
        *,
        result_ref: str | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise IngestError("unknown_job", f"Job {job_id} was not found.")
            job["status"] = status
            if result_ref is not None:
                job["result_ref"] = result_ref
            if error is not None:
                job["error"] = error
            self._dump()

    def get_status(self, job_id: str) -> dict[str, Any]:
        job = self._jobs.get(job_id)
        if job is None:
            raise IngestError("unknown_job", f"Job {job_id} was not found.")
        return dict(job)

    def _load(self) -> None:
        if self._path.is_file():
            self._jobs = json.loads(self._path.read_text(encoding="utf-8"))

    def _dump(self) -> None:
        self._path.write_text(json.dumps(self._jobs, indent=2), encoding="utf-8")
