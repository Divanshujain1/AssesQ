"""Owner: P3 - Ingestion limits, supported formats, and indexing policy knobs."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INGEST_ROOT = BACKEND_ROOT / "data" / "ingest"

SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx"})
SUPPORTED_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
# Aligns with P1's stated 20 MB upload cap until storage.py is implemented.
MAX_FILE_BYTES = 20 * 1024 * 1024
MIN_TEXT_LAYER_CHARS = 24

DOCUMENT_KINDS = frozenset(
    {
        "academic_notes",
        "syllabus",
        "textbook_reference",
        "question_paper",
        "answer_key",
        "hidden_tests",
    }
)
INDEXABLE_KINDS = frozenset({"academic_notes", "syllabus", "textbook_reference"})
GRADING_KINDS = frozenset({"answer_key", "hidden_tests"})
NEVER_AUTO_INDEX_KINDS = frozenset({"question_paper", "answer_key", "hidden_tests"})
TRUSTED_CONFIRMATION_SOURCES = frozenset({"faculty", "server_policy"})

RAG_DOC_KIND = {
    "academic_notes": "course_material",
    "syllabus": "syllabus",
    "textbook_reference": "textbook",
    "question_paper": "question_paper",
    "answer_key": "answer_key",
    "hidden_tests": "hidden_tests",
}

FILENAME_KIND_HINTS = (
    ("hidden_test", "hidden_tests"),
    ("hidden-test", "hidden_tests"),
    ("answer_key", "answer_key"),
    ("answer-key", "answer_key"),
    ("answerkey", "answer_key"),
    ("question_paper", "question_paper"),
    ("question-paper", "question_paper"),
    ("syllabus", "syllabus"),
    ("textbook", "textbook_reference"),
)


def ingest_root() -> Path:
    override = (os.environ.get("INGEST_DATA_DIR") or "").strip()
    return Path(override) if override else DEFAULT_INGEST_ROOT


def max_file_bytes() -> int:
    raw = (os.environ.get("INGEST_MAX_FILE_BYTES") or "").strip()
    return int(raw) if raw else MAX_FILE_BYTES


def sync_jobs_enabled() -> bool:
    raw = (os.environ.get("INGEST_SYNC_JOBS") or "true").strip().lower()
    return raw in {"1", "true", "yes", "on"}
