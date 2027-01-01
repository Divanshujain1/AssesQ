# P3 Phase 2 — unresolved P1 dependencies

Ingestion currently runs on local fixtures so P3 can finish Docling/OCR without waiting on platform infrastructure. These P1 contracts are still stubs:

| Dependency | P1 owner | Current P3 stand-in | Needed for |
|---|---|---|---|
| `app.core.storage.upload_file(bucket, key, data, content_type)` | `backend/app/core/storage.py` | `LocalFileStorage` | Durable object storage, MIME/size enforcement, signed URLs |
| `app.core.queue.enqueue(job_type, payload, actor_id, course_id)` | `backend/app/core/queue.py` | `LocalJobQueue` (sync by default) | Background ingestion jobs and `GET /jobs/{id}` |
| `app.core.worker` dispatch | `backend/app/core/worker.py` | In-process handler on the local queue | Worker process for Docling/OCR |
| Auth / RBAC (`actor_id`, faculty role, course ownership) | `backend/app/auth/` | Caller-supplied `actor_id` | Trusted faculty classification identity |
| `documents` table + migrations | `backend/app/db/` | `backend/data/ingest/registry.json` | Persistent document lifecycle |
| `jobs` repository | `backend/app/db/repositories/jobs.py` | `backend/data/ingest/jobs.json` | Job status polling |
| `app.main` router mount | `backend/app/main.py` | Service API; ingest router is implemented but not mounted | HTTP `POST /assignments/{id}/documents` |
| Grading vault writes | `backend/app/db/vault.py` | Local unindexed storage for `answer_key` / `hidden_tests` | Server-only key/test custody |
| Shared FastAPI/Pydantic deps | `backend/requirements/requirements-p1.txt` | Not installed in the current P3 venv | Mounting the ingest router |

P3 will switch `IngestionService` onto the P1 helpers without changing `rag.retrieve()` or `index_document()`.
