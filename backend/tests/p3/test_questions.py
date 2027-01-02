"""Owner: P3 - Question segmentation, validation, review, and solver gating."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ["RAG_STORE"] = "memory"
os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
os.environ["RAG_ENABLE_FLASHRANK"] = "false"
os.environ["INGEST_SYNC_JOBS"] = "true"

from app.ingest.docling_parser import parse_document
from app.ingest.errors import IngestError
from app.ingest.question_llm import set_llm_completer
from app.ingest.question_service import QuestionService, reset_question_service
from app.ingest.question_splitter import split_questions
from app.ingest.question_store import QuestionStore
from app.ingest.question_validate import validate_extraction
from app.ingest.service import IngestionService, reset_ingestion_service
from app.ingest.adapters import LocalFileStorage, LocalJobQueue
from app.ingest.registry import DocumentRegistry
from app.rag.retriever import retrieve
from app.rag.store import get_store, reset_store
from tests.p3.question_papers import LABELLED_UNIVERSITY, build_question_fixtures


@pytest.fixture(scope="session")
def papers(tmp_path_factory) -> dict[str, Path]:
    return build_question_fixtures(tmp_path_factory.mktemp("question_papers"))


@pytest.fixture(autouse=True)
def _question_env(tmp_path, monkeypatch):
    os.environ["RAG_STORE"] = "memory"
    os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
    os.environ["RAG_ENABLE_FLASHRANK"] = "false"
    monkeypatch.setenv("INGEST_DATA_DIR", str(tmp_path / "ingest"))
    reset_store()
    reset_ingestion_service()
    reset_question_service()
    set_llm_completer(None)
    yield
    set_llm_completer(None)
    reset_store()
    reset_ingestion_service()
    reset_question_service()


@pytest.fixture
def questions(tmp_path) -> QuestionService:
    return QuestionService(QuestionStore(tmp_path / "ingest"))


def _extract(path: Path, questions: QuestionService, assignment_id: str = "asg-1"):
    parsed = parse_document(path)
    return questions.extract_from_parsed(
        parsed,
        assignment_id=assignment_id,
        doc_id="doc-paper",
        source=path.name,
        doc_kind="question_paper",
    ), parsed


def _by_token(payload: dict, token: str) -> dict:
    matches = [
        question
        for question in payload["questions"]
        if token.lower() in (question.get("original_text") or question.get("text") or "").lower()
    ]
    assert matches, f"No extracted question contained {token!r}: {payload['questions']}"
    return matches[0]


def test_university_pdf_segments_main_nested_or_and_instructions(papers, questions):
    payload, parsed = _extract(papers["university_pdf"], questions)
    assert "Attempt all questions" in " ".join(payload["paper"]["instructions"])
    q1 = _by_token(payload, "binary search invariant")
    assert q1["number"] in {"1", "Q1"}
    assert q1["marks"] == 8
    assert q1["outcomes"] == ["CO2"]
    assert q1["page"] == 1
    child_a = _by_token(payload, "reverse a singly linked list")
    child_b = _by_token(payload, "time complexity")
    assert child_a["parent_id"]
    assert child_b["parent_id"] == child_a["parent_id"]
    or_items = [question for question in payload["questions"] if question.get("or_group")]
    assert len(or_items) >= 2
    q4 = _by_token(payload, "Trace BFS")
    assert q4["page"] == 2
    assert "Router" in (q4["original_text"] + q4["text"])
    assert parsed.format == "pdf"


def test_numeric_and_roman_numbering(papers, questions):
    numeric, _ = _extract(papers["numeric_pdf"], questions, "asg-num")
    numbers = {question["number"] for question in numeric["questions"]}
    assert {"1", "2", "3"} <= numbers
    roman, _ = _extract(papers["roman_pdf"], questions, "asg-rom")
    roman_numbers = {question["number"] for question in roman["questions"]}
    assert "I" in roman_numbers and "II" in roman_numbers
    nested = [question for question in roman["questions"] if question.get("parent_id")]
    assert nested
    assert {question["number"] for question in nested} >= {"(i)", "(ii)"}


def test_code_blocks_and_tables_are_preserved(papers, questions):
    payload, _ = _extract(papers["code_table_pdf"], questions, "asg-code")
    code_q = _by_token(payload, "binary_search")
    assert "def binary_search" in code_q["original_text"]
    table_q = _by_token(payload, "Use the table")
    assert "O(log n)" in table_q["original_text"]


def test_question_spanning_pages_keeps_continuation(papers, questions):
    payload, _ = _extract(papers["spanning_pdf"], questions, "asg-span")
    q1 = _by_token(payload, "graph traversal")
    collapsed = " ".join(q1["original_text"].split())
    assert "queue or stack" in collapsed
    assert 1 in q1["pages"] and 2 in q1["pages"]
    q2 = _by_token(payload, "bipartite")
    assert q2["page"] == 2


def test_docx_question_paper_extracts_without_invented_pages(papers, questions):
    payload, parsed = _extract(papers["docx_paper"], questions, "asg-docx")
    assert parsed.format == "docx"
    q1 = _by_token(payload, "stack overflow")
    q2 = _by_token(payload, "queue using two stacks")
    assert q1["page"] is None
    assert q2["marks"] == 10
    assert q2["type"] == "code"


def test_ocr_question_paper_segments_scanned_questions(papers, questions):
    payload, parsed = _extract(papers["ocr_paper"], questions, "asg-ocr")
    assert parsed.ocr_pages == [1]
    blob = " ".join(question["original_text"] for question in payload["questions"]).upper()
    assert "BINARY SEARCH" in blob
    assert "REVERSE" in blob
    assert any(question["number"] for question in payload["questions"])


def test_missing_and_duplicate_marks_are_flagged(papers, questions):
    payload, _ = _extract(papers["missing_marks_pdf"], questions, "asg-miss")
    codes = {warning["code"] for warning in payload["warnings"]}
    assert "duplicate_number" in codes
    assert "missing_marks" in codes
    assert any(question["marks"] is None for question in payload["questions"])


def test_ambiguous_document_is_preserved_for_review(papers, questions):
    payload, _ = _extract(papers["ambiguous_pdf"], questions, "asg-amb")
    assert payload["questions"]
    assert any("ambiguous_document" in question["review_flags"] or "missing_number" in question["review_flags"] for question in payload["questions"])
    assert "take-home" in payload["questions"][0]["original_text"]


def test_segmentation_and_marks_accuracy_against_labels(papers, questions):
    payload, _ = _extract(papers["university_pdf"], questions, "asg-acc")
    extracted_tokens = []
    marks_hits = 0
    marks_total = 0
    for label in LABELLED_UNIVERSITY:
        match = _by_token(payload, label["token"])
        extracted_tokens.append(label["token"])
        if label["marks"] is not None:
            marks_total += 1
            if match["marks"] == label["marks"]:
                marks_hits += 1
    recall = len(extracted_tokens) / len(LABELLED_UNIVERSITY)
    marks_accuracy = marks_hits / marks_total
    assert recall == 1.0
    assert marks_accuracy == 1.0


def test_faculty_correction_preserves_original_and_blocks_solver(papers, questions):
    payload, _ = _extract(papers["university_pdf"], questions, "asg-review")
    q1 = _by_token(payload, "binary search invariant")
    original = payload["original_extraction"]["questions"][0]["original_text"]
    with pytest.raises(IngestError, match="Unapproved"):
        questions.records_for_solver("asg-review")
    patched = questions.patch_question(
        "asg-review",
        q1["id"],
        {"text": "Explain binary search on a rotated array.", "marks": 8, "type": "written", "outcomes": ["CO2"]},
        actor_id="faculty-1",
    )
    assert patched["corrected"]["text"].startswith("Explain binary search on a rotated")
    stored = questions.list_questions("asg-review")
    assert stored["original_extraction"]["questions"][0]["original_text"] == original
    approved = questions.approve_questions("asg-review", actor_id="faculty-1")
    assert approved["approved_for_solver"] is True
    solver_rows = questions.records_for_solver("asg-review")
    assert solver_rows
    assert set(solver_rows[0]) == {"id", "question_text", "marks", "time_minutes", "type"}
    assert all("rubric" not in row and "answer_key" not in row for row in solver_rows)


def test_answer_keys_are_not_segmented(questions):
    with pytest.raises(IngestError, match="Answer keys"):
        questions.extract_from_parsed(
            {"markdown": "Correct answer: return mid.", "blocks": [], "pages": [], "source": "key.pdf", "format": "pdf"},
            assignment_id="asg-key",
            doc_id="key-1",
            source="key.pdf",
            doc_kind="answer_key",
        )


def test_llm_fallback_is_optional_and_never_receives_keys(papers, questions):
    calls = []

    def fake_complete(**kwargs):
        calls.append(kwargs)
        return {"questions": [{"id": "q1", "text": "Discuss the classroom problems.", "marks": None, "type": "written"}]}

    set_llm_completer(fake_complete)
    payload, _ = _extract(papers["ambiguous_pdf"], questions, "asg-llm")
    assert payload["questions"]
    assert calls
    assert "return mid" not in str(calls)
    blocked = split_questions({"markdown": "secret", "blocks": [], "pages": [], "source": "x", "format": "pdf"})
    from app.ingest.question_llm import apply_llm_fallback

    result = apply_llm_fallback(blocked, paper_text="secret", doc_kind="answer_key", source="key.pdf", doc_id="k")
    assert any(warning["code"] == "llm_fallback_blocked" for warning in result.warnings)


def test_ingested_question_paper_stays_out_of_rag(papers, tmp_path):
    service = IngestionService(
        storage=LocalFileStorage(tmp_path / "objects"),
        queue=LocalJobQueue(sync=True),
        registry=DocumentRegistry(tmp_path / "ingest"),
    )
    result = service.submit(
        filename="university_ese.pdf",
        data=papers["university_pdf"].read_bytes(),
        course_id="dsa-101",
        institution_id="pict",
        actor_id="faculty-1",
        declared_kind="question_paper",
        classification_confirmed=True,
        confirmation_source="faculty",
        assignment_id="asg-ingest",
    )
    assert result.status == "stored_unindexed"
    assert result.indexed is False
    stored = service.get_document(result.doc_id)
    assert stored["question_extraction"]["question_count"] >= 5
    assert retrieve("dsa-101", "binary search invariant", institution_id="pict") == []
    assert get_store().list_course_chunks("dsa-101") == []


def test_dot_numbering_on_parsed_document():
    parsed = {
        "source": "dots.pdf",
        "format": "pdf",
        "markdown": "1. Define hashing. [4]\n2. Explain collisions. [6]",
        "blocks": [
            {"kind": "paragraph", "text": "1. Define hashing. [4]", "page": 1, "level": None},
            {"kind": "paragraph", "text": "2. Explain collisions. [6]", "page": 1, "level": None},
        ],
        "pages": [],
        "page_count": 1,
    }
    result = validate_extraction(split_questions(parsed, source="dots.pdf", doc_id="dots"))
    numbers = {question.number for question in result.questions}
    assert numbers == {"1", "2"}
    assert [question.marks for question in result.questions] == [4, 6]


def test_declared_total_mismatch_requires_faculty_review_without_changing_marks():
    parsed = {
        "source": "mismatch.pdf",
        "format": "pdf",
        "markdown": "Maximum Marks: 40\nQ1. Explain hashing. [8]\nQ2. Explain collisions. [8]",
        "blocks": [
            {"kind": "paragraph", "text": "Maximum Marks: 40", "page": 1},
            {"kind": "paragraph", "text": "Q1. Explain hashing. [8]", "page": 1},
            {"kind": "paragraph", "text": "Q2. Explain collisions. [8]", "page": 1},
        ],
        "pages": [],
    }
    result = validate_extraction(split_questions(parsed, source="mismatch.pdf", doc_id="mismatch"))
    assert result.marks_summary["declared_total_marks"] == 40
    assert result.marks_summary["computed_total_marks"] == 16
    assert [question.marks for question in result.questions] == [8, 8]
    assert any(warning["code"] == "total_marks_mismatch" for warning in result.warnings)


def test_unresolved_marks_mismatch_cannot_bypass_approval(questions):
    parsed = {
        "source": "mismatch.pdf",
        "format": "pdf",
        "markdown": "Maximum Marks: 40\nQ1. Explain hashing. [8]\nQ2. Explain collisions. [8]",
        "blocks": [
            {"kind": "paragraph", "text": "Maximum Marks: 40", "page": 1},
            {"kind": "paragraph", "text": "Q1. Explain hashing. [8]", "page": 1},
            {"kind": "paragraph", "text": "Q2. Explain collisions. [8]", "page": 1},
        ],
        "pages": [],
    }
    payload = questions.extract_from_parsed(
        parsed,
        assignment_id="asg-mismatch",
        doc_id="mismatch",
        source="mismatch.pdf",
        doc_kind="question_paper",
        use_llm_fallback=False,
    )
    original_marks = [question["marks"] for question in payload["questions"]]
    with pytest.raises(IngestError, match="Faculty must review"):
        questions.approve_questions("asg-mismatch", actor_id="faculty-1")
    stored = questions.list_questions("asg-mismatch")
    assert stored["approved_for_solver"] is False
    assert [question["marks"] for question in stored["questions"]] == original_marks
    approved = questions.approve_questions(
        "asg-mismatch",
        actor_id="faculty-1",
        acknowledge_total_mismatch=True,
    )
    assert approved["approved_for_solver"] is True
    assert approved["marks_review"]["computed_total_marks"] == 16
    assert [question["marks"] for question in approved["questions"]] == original_marks
    assert approved["marks_summary"]["declared_total_marks"] == 40
    assert approved["marks_summary"]["computed_total_marks"] == 16


def test_validate_extraction_counts_or_groups_once():
    parsed = {
        "source": "or.pdf",
        "format": "pdf",
        "markdown": "Maximum Marks: 8\nQ1. Hashing. [8]\nOR\nQ1. Trees. [8]",
        "blocks": [
            {"kind": "paragraph", "text": "Maximum Marks: 8", "page": 1},
            {"kind": "paragraph", "text": "Q1. Hashing. [8]", "page": 1},
            {"kind": "paragraph", "text": "OR", "page": 1},
            {"kind": "paragraph", "text": "Q1. Trees. [8]", "page": 1},
        ],
        "pages": [],
    }
    result = validate_extraction(split_questions(parsed, source="or.pdf", doc_id="d1"))
    assert result.marks_summary["computed_total_marks"] == 8
