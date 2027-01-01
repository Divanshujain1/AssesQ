"""Owner: P3 - PDF/DOCX/OCR parsing, classification, lifecycle, and RAG exclusion."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ["RAG_STORE"] = "memory"
os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
os.environ["RAG_ENABLE_FLASHRANK"] = "false"
os.environ["INGEST_SYNC_JOBS"] = "true"

from app.ingest.classification import confirm_classification, suggest_kind_from_filename
from app.ingest.docling_parser import parse_document
from app.ingest.errors import ExtractionError, IngestError
from app.ingest.ocr import inspect_pdf_text_layer
from app.ingest.service import IngestionService, reset_ingestion_service
from app.ingest.adapters import LocalFileStorage, LocalJobQueue
from app.ingest.registry import DocumentRegistry
from app.rag.retriever import retrieve
from app.rag.store import get_store, reset_store
from tests.p3.ingest_docs import build_fixture_dir


@pytest.fixture(scope="session")
def fixtures(tmp_path_factory) -> dict[str, Path]:
    return build_fixture_dir(tmp_path_factory.mktemp("ingest_docs"))


@pytest.fixture(autouse=True)
def _ingest_env(tmp_path, monkeypatch):
    os.environ["RAG_STORE"] = "memory"
    os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
    os.environ["RAG_ENABLE_FLASHRANK"] = "false"
    os.environ["INGEST_SYNC_JOBS"] = "true"
    monkeypatch.setenv("INGEST_DATA_DIR", str(tmp_path / "ingest"))
    reset_store()
    reset_ingestion_service()
    yield
    reset_store()
    reset_ingestion_service()


@pytest.fixture
def service(tmp_path) -> IngestionService:
    root = tmp_path / "ingest"
    return IngestionService(
        storage=LocalFileStorage(root / "objects"),
        queue=LocalJobQueue(sync=True),
        registry=DocumentRegistry(root),
    )


def _submit(service: IngestionService, path: Path, **overrides):
    payload = {
        "filename": path.name,
        "data": path.read_bytes(),
        "course_id": "dsa-101",
        "institution_id": "pict",
        "actor_id": "faculty-1",
        "declared_kind": "academic_notes",
        "classification_confirmed": True,
        "confirmation_source": "faculty",
    }
    payload.update(overrides)
    return service.submit(**payload)


def test_pdf_parser_preserves_headings_paragraphs_and_pages(fixtures):
    parsed = parse_document(fixtures["notes_pdf"])
    assert parsed.format == "pdf"
    assert parsed.page_count == 2
    kinds = {block.kind for block in parsed.blocks}
    assert "heading" in kinds
    assert "paragraph" in kinds
    assert any(block.page == 1 and "PAGEONE_TOKEN" in block.text for block in parsed.blocks)
    assert any(block.page == 2 and "PAGETWO_TOKEN" in block.text for block in parsed.blocks)
    assert all(block.page in {1, 2} for block in parsed.blocks)
    assert "Binary Search Notes" in parsed.markdown


def test_pdf_parser_preserves_tables(fixtures):
    parsed = parse_document(fixtures["table_pdf"])
    tables = [block for block in parsed.blocks if block.kind == "table"]
    assert tables
    assert tables[0].page == 1
    assert "Binary search" in tables[0].text
    assert "O(log n)" in tables[0].text


def test_docx_parser_preserves_structure_without_inventing_pages(fixtures):
    parsed = parse_document(fixtures["syllabus_docx"])
    assert parsed.format == "docx"
    assert parsed.page_count is None
    assert all(block.page is None for block in parsed.blocks)
    assert all(page.page is None for page in parsed.pages)
    kinds = {block.kind for block in parsed.blocks}
    assert "heading" in kinds
    assert "paragraph" in kinds
    assert "table" in kinds
    assert "DOCX_TOKEN" in parsed.markdown
    assert "Binary search" in parsed.markdown


def test_scanned_pdf_is_detected_and_ocr_extracts_text(fixtures):
    inspection = inspect_pdf_text_layer(fixtures["scanned_pdf"])
    assert inspection.requires_ocr
    assert inspection.ocr_pages == [1]
    parsed = parse_document(fixtures["scanned_pdf"])
    assert parsed.ocr_pages == [1]
    assert parsed.pages[0].extraction == "ocr"
    assert parsed.pages[0].ocr_succeeded is True
    combined = parsed.markdown.upper()
    assert "QUICKSORT" in combined or "PIVOT" in combined
    assert parsed.blocks[0].page == 1


def test_mixed_pdf_uses_text_layer_and_ocr_with_page_citations(fixtures):
    inspection = inspect_pdf_text_layer(fixtures["mixed_pdf"])
    assert inspection.mixed
    assert inspection.text_layer_pages == [1]
    assert inspection.ocr_pages == [2]
    parsed = parse_document(fixtures["mixed_pdf"])
    page1 = next(page for page in parsed.pages if page.page == 1)
    page2 = next(page for page in parsed.pages if page.page == 2)
    assert page1.extraction == "text_layer"
    assert "MIXED_TEXT_TOKEN" in page1.text
    assert page2.extraction == "ocr"
    assert page2.ocr_succeeded is True
    assert "MIXED_SCAN_TOKEN" in page2.text
    assert "priority" in page2.text.lower()


def test_blank_scanned_pdf_reports_ocr_failure(fixtures):
    with pytest.raises(ExtractionError) as exc:
        parse_document(fixtures["blank_scan_pdf"])
    assert exc.value.code in {"ocr_failed", "empty_extraction"}
    assert "ocr" in exc.value.message.lower() or "usable text" in exc.value.message.lower()


def test_malformed_pdf_fails_explicitly(fixtures):
    with pytest.raises(IngestError) as exc:
        parse_document(fixtures["malformed_pdf"])
    assert exc.value.code in {"malformed_document", "extraction_failed"}
    assert exc.value.message


def test_unsupported_and_disguised_files_are_rejected(service, fixtures):
    txt = _submit(service, fixtures["unsupported_txt"])
    assert txt.status == "rejected"
    assert txt.error["code"] == "unsupported_type"
    disguised = _submit(service, fixtures["disguised_pdf"])
    assert disguised.status == "rejected"
    assert disguised.error["code"] == "malformed_document"


def test_oversized_file_is_rejected(service, fixtures, monkeypatch):
    monkeypatch.setenv("INGEST_MAX_FILE_BYTES", "64")
    result = _submit(service, fixtures["notes_pdf"])
    assert result.status == "rejected"
    assert result.error["code"] == "file_too_large"


def test_academic_pdf_is_indexed_with_page_citations(service, fixtures):
    result = _submit(service, fixtures["notes_pdf"], filename="notes.pdf")
    assert result.status == "indexed"
    assert result.indexed is True
    hits = retrieve("dsa-101", "PAGETWO_TOKEN remaining interval", institution_id="pict")
    assert hits
    assert hits[0]["source"] == "notes.pdf"
    assert hits[0]["page"] == 2
    assert set(hits[0]) == {"chunk_id", "text", "source", "page"}
    page_one = retrieve("dsa-101", "PAGEONE_TOKEN sorted array", institution_id="pict")
    assert page_one
    assert page_one[0]["page"] == 1


def test_docx_index_does_not_invent_page_citations(service, fixtures):
    result = _submit(
        service,
        fixtures["syllabus_docx"],
        declared_kind="syllabus",
        filename="syllabus.docx",
    )
    assert result.status == "indexed"
    hits = retrieve("dsa-101", "DOCX_TOKEN binary search", institution_id="pict")
    assert hits
    assert hits[0]["source"] == "syllabus.docx"
    assert hits[0]["page"] is None


def test_duplicate_upload_does_not_create_a_second_document(service, fixtures):
    first = _submit(service, fixtures["notes_pdf"])
    second = _submit(service, fixtures["notes_pdf"])
    assert first.status == "indexed"
    assert second.status == "duplicate"
    assert second.duplicate_of == first.doc_id
    chunks = get_store().list_course_chunks("dsa-101")
    sources = {chunk["source"] for chunk in chunks}
    assert sources == {"notes.pdf"}


def test_replacement_removes_stale_chunks(service, fixtures):
    first = _submit(service, fixtures["replace_v1"], filename="notes.pdf")
    assert first.status == "indexed"
    replaced = _submit(
        service,
        fixtures["replace_v2"],
        filename="notes.pdf",
        replace_doc_id=first.doc_id,
    )
    assert replaced.status == "replaced"
    assert replaced.doc_id == first.doc_id
    new_hits = retrieve("dsa-101", "NEW_REPLACE_TOKEN binary search", institution_id="pict")
    old_hits = retrieve("dsa-101", "OLD_REPLACE_TOKEN linear search", institution_id="pict")
    assert new_hits
    assert "NEW_REPLACE_TOKEN" in new_hits[0]["text"]
    assert all("OLD_REPLACE_TOKEN" not in hit["text"] for hit in old_hits)


def test_question_papers_are_parsed_but_not_auto_indexed(service, fixtures):
    result = _submit(
        service,
        fixtures["question_pdf"],
        declared_kind="question_paper",
        filename="midterm_questions.pdf",
    )
    assert result.status == "stored_unindexed"
    assert result.indexed is False
    assert result.parsed is not None
    assert retrieve("dsa-101", "Q PAPER TOKEN", institution_id="pict") == []
    assert get_store().list_course_chunks("dsa-101") == []


def test_answer_keys_and_hidden_tests_never_enter_rag(service, fixtures):
    key = _submit(
        service,
        fixtures["answer_pdf"],
        declared_kind="answer_key",
        filename="answer_key.pdf",
    )
    hidden = _submit(
        service,
        fixtures["hidden_pdf"],
        declared_kind="hidden_tests",
        filename="hidden_tests.pdf",
        course_id="dsa-101",
    )
    assert key.status == "stored_unindexed"
    assert hidden.status == "stored_unindexed"
    assert retrieve("dsa-101", "ANSWER KEY TOKEN", institution_id="pict") == []
    assert retrieve("dsa-101", "HIDDEN TEST TOKEN", institution_id="pict") == []
    payloads = [chunk.get("payload") or {} for chunk in get_store().list_course_chunks("dsa-101")]
    assert payloads == []


def test_llm_classification_is_rejected(service, fixtures):
    result = _submit(
        service,
        fixtures["notes_pdf"],
        confirmation_source="llm",
        classification_confirmed=True,
    )
    assert result.status == "failed"
    assert result.error["code"] == "untrusted_classification"
    assert retrieve("dsa-101", "PAGEONE_TOKEN", institution_id="pict") == []


def test_unconfirmed_classification_is_not_indexed(service, fixtures):
    result = _submit(
        service,
        fixtures["notes_pdf"],
        classification_confirmed=False,
        confirmation_source=None,
    )
    assert result.status == "awaiting_classification"
    assert result.indexed is False
    assert retrieve("dsa-101", "PAGEONE_TOKEN", institution_id="pict") == []


def test_filename_hint_cannot_override_trusted_policy():
    assert suggest_kind_from_filename("week3_answer_key.pdf") == "answer_key"
    with pytest.raises(IngestError) as exc:
        confirm_classification(
            declared_kind="academic_notes",
            confirmed=True,
            confirmed_by="faculty-1",
            confirmation_source="faculty",
            filename="week3_answer_key.pdf",
        )
    assert exc.value.code == "classification_policy"


def test_malformed_upload_reports_job_failure(service, fixtures):
    result = _submit(service, fixtures["malformed_pdf"], filename="malformed.pdf")
    assert result.status == "failed"
    assert result.error["code"] in {"malformed_document", "extraction_failed"}
    job = service.get_job(result.job_id)
    assert job["status"] == "failed"
    assert job["error"]
