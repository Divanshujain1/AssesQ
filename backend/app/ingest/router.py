"""Owner: P3 - Routes: POST /assignments/{id}/documents, GET/PATCH /assignments/{id}/questions.

FastAPI is provided by P1; the service layer is the integration surface until
`app.main` mounts this router.
"""

from __future__ import annotations

from app.ingest.errors import IngestError
from app.ingest.question_service import get_question_service
from app.ingest.service import get_ingestion_service

try:
    from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile
except Exception:  # pragma: no cover - FastAPI is a P1 dependency
    APIRouter = None  # type: ignore
    router = None
else:
    router = APIRouter(tags=["ingest"])

    @router.post("/assignments/{assignment_id}/documents")
    async def upload_assignment_document(
        assignment_id: str,
        file: UploadFile = File(...),
        course_id: str = Form(...),
        institution_id: str = Form(...),
        actor_id: str = Form(...),
        declared_kind: str | None = Form(None),
        classification_confirmed: bool = Form(False),
        confirmation_source: str | None = Form(None),
        replace_doc_id: str | None = Form(None),
    ):
        data = await file.read()
        try:
            result = get_ingestion_service().submit(
                filename=file.filename or "upload.bin",
                data=data,
                course_id=course_id,
                institution_id=institution_id,
                actor_id=actor_id,
                declared_kind=declared_kind,
                classification_confirmed=classification_confirmed,
                confirmation_source=confirmation_source,
                replace_doc_id=replace_doc_id,
                assignment_id=assignment_id,
            )
        except IngestError as exc:
            raise HTTPException(status_code=400, detail=exc.as_envelope()) from exc
        return {"job_id": result.job_id, "document": result.as_dict()}

    @router.get("/documents/{doc_id}")
    def get_document_status(doc_id: str):
        try:
            return get_ingestion_service().get_document(doc_id)
        except IngestError as exc:
            raise HTTPException(status_code=404, detail=exc.as_envelope()) from exc

    @router.get("/assignments/{assignment_id}/questions")
    def list_questions(assignment_id: str):
        try:
            payload = get_question_service().list_questions(assignment_id)
        except IngestError as exc:
            raise HTTPException(status_code=404, detail=exc.as_envelope()) from exc
        questions = []
        for item in payload.get("questions") or []:
            contract = {
                "id": item.get("id"),
                "text": (item.get("corrected") or {}).get("text", item.get("text")),
                "marks": (item.get("corrected") or {}).get("marks", item.get("marks")),
                "time_minutes": (item.get("corrected") or {}).get("time_minutes", item.get("time_minutes")),
                "outcomes": (item.get("corrected") or {}).get("outcomes", item.get("outcomes")),
                "type": (item.get("corrected") or {}).get("type", item.get("type")),
                "rubric": item.get("rubric") or [],
            }
            questions.append({**contract, "review": item})
        return {
            "assignment_id": assignment_id,
            "approved_for_solver": payload.get("approved_for_solver"),
            "questions": questions,
            "warnings": payload.get("warnings") or [],
            "original_extraction": payload.get("original_extraction"),
        }

    @router.patch("/assignments/{assignment_id}/questions")
    def patch_questions(assignment_id: str, body: dict = Body(...)):
        question_id = str(body.get("id") or body.get("question_id") or "")
        actor_id = str(body.get("actor_id") or "")
        patch = {key: body[key] for key in ("text", "marks", "type", "outcomes", "time_minutes", "number") if key in body}
        try:
            if body.get("approve"):
                return get_question_service().approve_questions(
                    assignment_id,
                    actor_id=actor_id,
                    acknowledge_total_mismatch=bool(body.get("acknowledge_total_mismatch")),
                )
            return get_question_service().patch_question(
                assignment_id,
                question_id,
                patch,
                actor_id=actor_id,
            )
        except IngestError as exc:
            raise HTTPException(status_code=400, detail=exc.as_envelope()) from exc
