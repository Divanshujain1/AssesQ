"""Owner: P3 - Ingestion worker orchestration (never indexes answer keys)."""

from __future__ import annotations

import tempfile
import uuid
from pathlib import Path
from typing import Any

from app.ingest.adapters import DocumentStorage, JobQueue, LocalFileStorage, LocalJobQueue
from app.ingest.classification import confirm_classification
from app.ingest.docling_parser import parse_document
from app.ingest.errors import ExtractionError, IngestError
from app.ingest.rag_bridge import delete_indexed_chunks, index_approved_document
from app.ingest.registry import DocumentRegistry
from app.ingest.schemas import IngestResult, ParsedDocument
from app.ingest.validation import validate_upload

INGEST_JOB_TYPE = "ingest_document"


class IngestionService:
    def __init__(
        self,
        storage: DocumentStorage | None = None,
        queue: JobQueue | None = None,
        registry: DocumentRegistry | None = None,
    ) -> None:
        self.storage = storage or LocalFileStorage()
        self.queue = queue or LocalJobQueue()
        self.registry = registry or DocumentRegistry()
        if hasattr(self.queue, "set_handler"):
            self.queue.set_handler(self._handle_job)

    def submit(
        self,
        *,
        filename: str,
        data: bytes,
        course_id: str,
        institution_id: str,
        actor_id: str,
        declared_kind: str | None = None,
        classification_confirmed: bool = False,
        confirmation_source: str | None = None,
        destination: str | None = None,
        replace_doc_id: str | None = None,
        assignment_id: str | None = None,
    ) -> IngestResult:
        course = (course_id or "").strip()
        institution = (institution_id or "").strip()
        actor = (actor_id or "").strip()
        if not course or not institution:
            raise IngestError("invalid_scope", "institution_id and course_id are required.")
        if not actor:
            raise IngestError("invalid_actor", "actor_id is required until P1 auth is available.")

        try:
            checked = validate_upload(filename, data)
        except IngestError as exc:
            doc_id = f"doc_{uuid.uuid4().hex[:12]}"
            result = IngestResult(
                job_id="",
                doc_id=doc_id,
                status="rejected",
                source=Path(filename or "upload").name,
                course_id=course,
                institution_id=institution,
                sha256="",
                declared_kind=declared_kind,
                error=exc.as_dict(),
            )
            return result

        duplicate = self.registry.find_duplicate(course_id=course, sha256=str(checked["sha256"]))
        if duplicate and not replace_doc_id:
            return IngestResult(
                job_id=duplicate.get("job_id") or "",
                doc_id=duplicate["doc_id"],
                status="duplicate",
                source=duplicate.get("source") or str(checked["source"]),
                course_id=course,
                institution_id=institution,
                sha256=str(checked["sha256"]),
                declared_kind=duplicate.get("declared_kind"),
                confirmed_kind=duplicate.get("confirmed_kind"),
                indexed=bool(duplicate.get("indexed")),
                indexed_doc_ids=list(duplicate.get("indexed_doc_ids") or []),
                duplicate_of=duplicate["doc_id"],
                storage_ref=duplicate.get("storage_ref"),
                warnings=["Identical file already ingested for this course."],
            )

        if replace_doc_id:
            existing = self.registry.get(replace_doc_id)
            if existing is None or existing.get("course_id") != course:
                raise IngestError(
                    "unknown_document",
                    f"Cannot replace unknown document {replace_doc_id}.",
                )

        doc_id = replace_doc_id or f"doc_{uuid.uuid4().hex[:12]}"
        storage_ref = self.storage.upload_file(
            "documents",
            f"{institution}/{course}/{doc_id}/{checked['source']}",
            data,
            str(checked["content_type"]),
        )
        payload = {
            "doc_id": doc_id,
            "filename": checked["source"],
            "storage_ref": storage_ref,
            "course_id": course,
            "institution_id": institution,
            "actor_id": actor,
            "declared_kind": declared_kind,
            "classification_confirmed": classification_confirmed,
            "confirmation_source": confirmation_source,
            "destination": destination,
            "replace_doc_id": replace_doc_id,
            "assignment_id": assignment_id,
            "sha256": checked["sha256"],
            "format": checked["format"],
        }
        job_id = self.queue.enqueue(INGEST_JOB_TYPE, payload, actor, course)
        record = self.registry.get(doc_id) or {}
        return self._result_from_record(record, job_id=job_id, fallback=payload)

    def get_document(self, doc_id: str) -> dict[str, Any]:
        record = self.registry.get(doc_id)
        if record is None:
            raise IngestError("unknown_document", f"Document {doc_id} was not found.")
        return record

    def get_job(self, job_id: str) -> dict[str, Any]:
        return self.queue.get_status(job_id)

    def _handle_job(self, job_id: str, payload: dict[str, Any]) -> None:
        self.queue.update_status(job_id, "running")
        try:
            result = self._process(job_id, payload)
            self.queue.update_status(job_id, "done" if result.status != "failed" else "failed", result_ref=result.doc_id, error=(result.error or {}).get("message"))
        except Exception as exc:
            self.queue.update_status(job_id, "failed", error=str(exc))
            raise

    def _process(self, job_id: str, payload: dict[str, Any]) -> IngestResult:
        doc_id = payload["doc_id"]
        previous = self.registry.get(payload["replace_doc_id"]) if payload.get("replace_doc_id") else None
        previous_indexed = list((previous or {}).get("indexed_doc_ids") or [])
        tmp_path: Path | None = None
        try:
            suffix = Path(str(payload["filename"])).suffix.lower()
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                handle.write(self.storage.download_file(payload["storage_ref"]))
                tmp_path = Path(handle.name)
            parsed = parse_document(tmp_path, source=str(payload["filename"]))
            classification = confirm_classification(
                declared_kind=payload.get("declared_kind"),
                confirmed=bool(payload.get("classification_confirmed")),
                confirmed_by=payload.get("actor_id") if payload.get("classification_confirmed") else None,
                confirmation_source=payload.get("confirmation_source"),
                filename=str(payload["filename"]),
                destination=payload.get("destination"),
            )
            indexed_ids: list[str] = []
            status = "parsed"
            indexed = False
            if not classification.confirmed_kind:
                status = "awaiting_classification"
            elif classification.index_allowed:
                indexed_ids = index_approved_document(
                    parsed,
                    classification=classification,
                    course_id=payload["course_id"],
                    institution_id=payload["institution_id"],
                    source=str(payload["filename"]),
                    doc_id=doc_id,
                    previous_indexed_ids=previous_indexed,
                )
                indexed = True
                status = "replaced" if payload.get("replace_doc_id") else "indexed"
            else:
                if previous_indexed:
                    delete_indexed_chunks(payload["course_id"], previous_indexed, doc_id)
                status = "stored_unindexed"

            record = {
                "doc_id": doc_id,
                "job_id": job_id,
                "status": status,
                "source": payload["filename"],
                "course_id": payload["course_id"],
                "institution_id": payload["institution_id"],
                "sha256": payload["sha256"],
                "declared_kind": payload.get("declared_kind"),
                "confirmed_kind": classification.confirmed_kind or None,
                "indexed": indexed,
                "indexed_doc_ids": indexed_ids,
                "storage_ref": payload["storage_ref"],
                "assignment_id": payload.get("assignment_id"),
                "parsed": parsed.as_dict(),
                "classification": classification.as_dict(),
                "error": None,
                "warnings": parsed.warnings,
                "ocr_pages": parsed.ocr_pages,
                "failed_pages": parsed.failed_pages,
            }
            if classification.confirmed_kind == "question_paper":
                from app.ingest.question_service import get_question_service

                assignment_key = str(payload.get("assignment_id") or doc_id)
                extraction = get_question_service().extract_from_parsed(
                    parsed,
                    assignment_id=assignment_key,
                    doc_id=doc_id,
                    source=str(payload["filename"]),
                    doc_kind="question_paper",
                )
                record["question_extraction"] = {
                    "assignment_id": assignment_key,
                    "question_count": len(extraction.get("questions") or []),
                    "warnings": extraction.get("warnings") or [],
                    "approved_for_solver": False,
                }
            self.registry.upsert(record)
            return self._result_from_record(record, job_id=job_id, parsed=parsed)
        except (IngestError, ExtractionError) as exc:
            record = {
                "doc_id": doc_id,
                "job_id": job_id,
                "status": "failed",
                "source": payload.get("filename"),
                "course_id": payload.get("course_id"),
                "institution_id": payload.get("institution_id"),
                "sha256": payload.get("sha256"),
                "declared_kind": payload.get("declared_kind"),
                "confirmed_kind": (previous or {}).get("confirmed_kind"),
                "indexed": bool((previous or {}).get("indexed")),
                "indexed_doc_ids": previous_indexed,
                "storage_ref": payload.get("storage_ref"),
                "error": exc.as_dict(),
                "warnings": [],
            }
            # Keep the previous successful version if a replacement fails.
            if previous and previous.get("status") in {"indexed", "stored_unindexed", "parsed", "replaced"}:
                kept = dict(previous)
                kept["last_replacement_error"] = exc.as_dict()
                kept["job_id"] = job_id
                self.registry.upsert(kept)
            else:
                self.registry.upsert(record)
            return IngestResult(
                job_id=job_id,
                doc_id=doc_id,
                status="failed",
                source=str(payload.get("filename") or ""),
                course_id=str(payload.get("course_id") or ""),
                institution_id=str(payload.get("institution_id") or ""),
                sha256=str(payload.get("sha256") or ""),
                declared_kind=payload.get("declared_kind"),
                error=exc.as_dict(),
                indexed=bool((previous or {}).get("indexed")),
                indexed_doc_ids=previous_indexed,
            )
        finally:
            if tmp_path and tmp_path.exists():
                tmp_path.unlink()

    def _result_from_record(
        self,
        record: dict[str, Any],
        *,
        job_id: str,
        fallback: dict[str, Any] | None = None,
        parsed: ParsedDocument | None = None,
    ) -> IngestResult:
        data = record or fallback or {}
        parsed_obj = parsed
        if parsed_obj is None and isinstance(data.get("parsed"), dict):
            parsed_obj = _parsed_from_dict(data["parsed"])
        classification = None
        if data.get("classification"):
            from app.ingest.schemas import ClassificationDecision

            classification = ClassificationDecision(**data["classification"])
        return IngestResult(
            job_id=job_id or data.get("job_id") or "",
            doc_id=str(data.get("doc_id") or ""),
            status=str(data.get("status") or "queued"),
            source=str(data.get("source") or data.get("filename") or ""),
            course_id=str(data.get("course_id") or ""),
            institution_id=str(data.get("institution_id") or ""),
            sha256=str(data.get("sha256") or ""),
            declared_kind=data.get("declared_kind"),
            confirmed_kind=data.get("confirmed_kind"),
            indexed=bool(data.get("indexed")),
            indexed_doc_ids=list(data.get("indexed_doc_ids") or []),
            duplicate_of=data.get("duplicate_of"),
            replaced_doc_id=data.get("replace_doc_id") or data.get("replaced_doc_id"),
            parsed=parsed_obj,
            classification=classification,
            error=data.get("error"),
            warnings=list(data.get("warnings") or []),
            storage_ref=data.get("storage_ref"),
        )


def _parsed_from_dict(payload: dict[str, Any]) -> ParsedDocument:
    from app.ingest.schemas import ParsedBlock, ParsedPage

    blocks = [ParsedBlock(**block) for block in payload.get("blocks") or []]
    pages = []
    for page in payload.get("pages") or []:
        pages.append(
            ParsedPage(
                page=page.get("page"),
                text=page.get("text") or "",
                blocks=[ParsedBlock(**block) for block in page.get("blocks") or []],
                extraction=page.get("extraction") or "text_layer",
                ocr_required=bool(page.get("ocr_required")),
                ocr_succeeded=page.get("ocr_succeeded"),
            )
        )
    return ParsedDocument(
        source=payload.get("source") or "",
        format=payload.get("format") or "",
        markdown=payload.get("markdown") or "",
        blocks=blocks,
        pages=pages,
        page_count=payload.get("page_count"),
        ocr_pages=list(payload.get("ocr_pages") or []),
        text_layer_pages=list(payload.get("text_layer_pages") or []),
        failed_pages=list(payload.get("failed_pages") or []),
        warnings=list(payload.get("warnings") or []),
        metadata=dict(payload.get("metadata") or {}),
    )


_SERVICE: IngestionService | None = None


def get_ingestion_service() -> IngestionService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = IngestionService()
    return _SERVICE


def reset_ingestion_service() -> None:
    global _SERVICE
    _SERVICE = None
