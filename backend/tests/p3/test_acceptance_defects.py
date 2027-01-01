"""Owner: P3 - Regression coverage for defects found during Phase 8 acceptance."""

from __future__ import annotations

from pathlib import Path

from app.ingest.docling_parser import parse_document
from tests.p3.acceptance.generate import generate_all, write_ground_truth


def test_docling_document_index_tables_keep_syllabus_text():
    write_ground_truth()
    files = generate_all()
    parsed = parse_document(files["syllabus:os-203"], source="os-203-syllabus.pdf")
    blob = parsed.markdown + " " + " ".join(page.text for page in parsed.pages)
    assert "SYLLABUS_OS_203_TOKEN" in blob
    assert "CO1:" in blob
    assert any(page.text.strip() for page in parsed.pages)
    dbms = parse_document(files["syllabus:dbms-202"], source="dbms-202-syllabus.pdf")
    dbms_blob = dbms.markdown + " " + " ".join(page.text for page in dbms.pages)
    assert "CO3:" in dbms_blob
    assert "Boyce-Codd" in dbms_blob or "Normalise" in dbms_blob or "normal" in dbms_blob.lower()
