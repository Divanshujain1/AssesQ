"""Owner: P3 - Document parsing (Docling/OCR) and ingestion package."""

from app.ingest.docling_parser import parse_document
from app.ingest.question_service import QuestionService, get_question_service
from app.ingest.question_splitter import split_questions
from app.ingest.service import IngestionService, get_ingestion_service

__all__ = [
    "IngestionService",
    "QuestionService",
    "get_ingestion_service",
    "get_question_service",
    "parse_document",
    "split_questions",
]
