"""Owner: P3 - Segment question papers, store review copies, and gate solver access."""

from __future__ import annotations

from typing import Any

from app.ingest.errors import IngestError
from app.ingest.question_llm import apply_llm_fallback
from app.ingest.question_schemas import CONTRACT_FIELDS, QuestionRecord, validate_question_record
from app.ingest.question_splitter import split_questions
from app.ingest.question_store import QuestionStore
from app.ingest.question_validate import validate_extraction
from app.ingest.schemas import ParsedDocument

ALLOWED_PATCH_FIELDS = {"text", "marks", "type", "outcomes", "time_minutes", "number"}
GRADING_KINDS = {"answer_key", "hidden_tests"}


class QuestionService:
    def __init__(self, store: QuestionStore | None = None) -> None:
        self.store = store or QuestionStore()

    def extract_from_parsed(
        self,
        parsed: ParsedDocument | dict[str, Any],
        *,
        assignment_id: str,
        doc_id: str,
        source: str,
        doc_kind: str,
        use_llm_fallback: bool = True,
    ) -> dict[str, Any]:
        kind = (doc_kind or "").strip().lower()
        if kind in GRADING_KINDS:
            raise IngestError(
                "grading_material_blocked",
                "Answer keys and hidden tests are not segmented into solver question records.",
            )
        if kind and kind != "question_paper":
            raise IngestError(
                "not_a_question_paper",
                "Question segmentation runs only on faculty-confirmed question papers.",
                details={"doc_kind": doc_kind},
            )

        result = split_questions(parsed, source=source, doc_id=doc_id)
        paper_text = parsed.markdown if isinstance(parsed, ParsedDocument) else str((parsed or {}).get("markdown") or "")
        if use_llm_fallback:
            result = apply_llm_fallback(
                result,
                paper_text=paper_text,
                doc_kind=kind or "question_paper",
                source=source,
                doc_id=doc_id,
            )
        result = validate_extraction(result)
        payload = {
            "assignment_id": assignment_id,
            "doc_id": doc_id,
            "source": source,
            "doc_kind": "question_paper",
            "status": "extracted",
            "approved_for_solver": False,
            "original_extraction": result.as_dict(),
            "questions": [question.as_dict() for question in result.questions],
            "warnings": result.warnings,
            "marks_summary": result.marks_summary,
            "paper": result.paper.as_dict(),
        }
        return self.store.upsert_assignment(assignment_id, payload)

    def list_questions(self, assignment_id: str) -> dict[str, Any]:
        row = self.store.get_assignment(assignment_id)
        if row is None:
            raise IngestError("unknown_assignment", f"No extracted questions for assignment {assignment_id}.")
        return row

    def patch_question(
        self,
        assignment_id: str,
        question_id: str,
        patch: dict[str, Any],
        *,
        actor_id: str,
    ) -> dict[str, Any]:
        if not (actor_id or "").strip():
            raise IngestError("invalid_actor", "Faculty actor_id is required to correct a question.")
        row = self.list_questions(assignment_id)
        updated = None
        for question in row["questions"]:
            if question["id"] != question_id:
                continue
            unknown = set(patch) - ALLOWED_PATCH_FIELDS
            if unknown:
                raise IngestError(
                    "invalid_patch",
                    f"Unsupported correction fields: {', '.join(sorted(unknown))}",
                )
            corrected = dict(question.get("corrected") or {})
            corrected.update(patch)
            candidate = {field: corrected.get(field, question.get(field)) for field in CONTRACT_FIELDS}
            candidate["id"] = question_id
            validate_question_record(candidate)
            question["corrected"] = corrected
            question["review_status"] = "corrected"
            question["needs_review"] = True
            updated = question
            break
        if updated is None:
            raise IngestError("unknown_question", f"Question {question_id} was not found.")
        row["approved_for_solver"] = False
        row["status"] = "corrected"
        row["last_corrected_by"] = actor_id
        self.store.upsert_assignment(assignment_id, row)
        return updated

    def approve_questions(
        self,
        assignment_id: str,
        *,
        actor_id: str,
        acknowledge_total_mismatch: bool = False,
    ) -> dict[str, Any]:
        if not (actor_id or "").strip():
            raise IngestError("invalid_actor", "Faculty actor_id is required to approve questions.")
        row = self.list_questions(assignment_id)
        mismatch = next(
            (warning for warning in row.get("warnings") or [] if warning.get("code") == "total_marks_mismatch"),
            None,
        )
        summary = row.get("marks_summary") or {}
        if mismatch and not acknowledge_total_mismatch:
            raise IngestError(
                "marks_review_required",
                "Declared and computed paper totals disagree. Faculty must review the inconsistency before approval.",
                details={
                    "declared_total_marks": summary.get("declared_total_marks"),
                    "computed_total_marks": summary.get("computed_total_marks"),
                    "warning": mismatch,
                },
            )
        for question in row["questions"]:
            if question.get("review_status") == "rejected":
                raise IngestError("rejected_question", "Rejected questions cannot be approved for solving.")
            question["review_status"] = "approved"
            question["needs_review"] = False
        if mismatch:
            # Faculty acknowledgement records review. It does not rewrite extracted marks.
            row["marks_review"] = {
                "acknowledged_total_mismatch": True,
                "actor_id": actor_id,
                "declared_total_marks": summary.get("declared_total_marks"),
                "computed_total_marks": summary.get("computed_total_marks"),
            }
        row["approved_for_solver"] = True
        row["status"] = "approved"
        row["approved_by"] = actor_id
        return self.store.upsert_assignment(assignment_id, row)

    def records_for_solver(self, assignment_id: str) -> list[dict[str, Any]]:
        row = self.list_questions(assignment_id)
        if not row.get("approved_for_solver"):
            raise IngestError(
                "questions_unapproved",
                "Unapproved question records cannot enter the solver flow.",
            )
        payloads = []
        for question in row["questions"]:
            record = QuestionRecord(**{key: question[key] for key in QuestionRecord.__dataclass_fields__ if key in question})
            if record.review_status != "approved" and question.get("review_status") != "approved":
                raise IngestError("questions_unapproved", "Unapproved question records cannot enter the solver flow.")
            payloads.append(record.solver_payload())
        return payloads


_QUESTIONS: QuestionService | None = None


def get_question_service() -> QuestionService:
    global _QUESTIONS
    if _QUESTIONS is None:
        _QUESTIONS = QuestionService()
    return _QUESTIONS


def reset_question_service() -> None:
    global _QUESTIONS
    _QUESTIONS = None
