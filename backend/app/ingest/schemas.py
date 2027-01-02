"""Owner: P3 - Upload metadata, parsed document, and ingestion status schemas."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

DocumentKind = Literal[
    "academic_notes",
    "syllabus",
    "textbook_reference",
    "question_paper",
    "answer_key",
    "hidden_tests",
]
ConfirmationSource = Literal["faculty", "server_policy"]
IngestStatus = Literal[
    "queued",
    "running",
    "rejected",
    "duplicate",
    "parsed",
    "awaiting_classification",
    "indexed",
    "stored_unindexed",
    "failed",
    "replaced",
]


@dataclass
class ParsedBlock:
    kind: str
    text: str
    page: int | None
    level: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParsedPage:
    page: int | None
    text: str
    blocks: list[ParsedBlock] = field(default_factory=list)
    extraction: str = "text_layer"
    ocr_required: bool = False
    ocr_succeeded: bool | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "text": self.text,
            "blocks": [block.as_dict() for block in self.blocks],
            "extraction": self.extraction,
            "ocr_required": self.ocr_required,
            "ocr_succeeded": self.ocr_succeeded,
        }


@dataclass
class ParsedDocument:
    source: str
    format: str
    markdown: str
    blocks: list[ParsedBlock]
    pages: list[ParsedPage]
    page_count: int | None
    ocr_pages: list[int] = field(default_factory=list)
    text_layer_pages: list[int] = field(default_factory=list)
    failed_pages: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "format": self.format,
            "markdown": self.markdown,
            "blocks": [block.as_dict() for block in self.blocks],
            "pages": [page.as_dict() for page in self.pages],
            "page_count": self.page_count,
            "ocr_pages": self.ocr_pages,
            "text_layer_pages": self.text_layer_pages,
            "failed_pages": self.failed_pages,
            "warnings": self.warnings,
            "metadata": self.metadata,
        }


@dataclass
class ClassificationDecision:
    declared_kind: str
    confirmed_kind: str
    confirmation_source: str
    confirmed_by: str
    suggested_kind: str | None = None
    index_allowed: bool = False
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IngestResult:
    job_id: str
    doc_id: str
    status: str
    source: str
    course_id: str
    institution_id: str
    sha256: str
    declared_kind: str | None = None
    confirmed_kind: str | None = None
    indexed: bool = False
    indexed_doc_ids: list[str] = field(default_factory=list)
    duplicate_of: str | None = None
    replaced_doc_id: str | None = None
    parsed: ParsedDocument | None = None
    classification: ClassificationDecision | None = None
    error: dict[str, Any] | None = None
    warnings: list[str] = field(default_factory=list)
    storage_ref: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "doc_id": self.doc_id,
            "status": self.status,
            "source": self.source,
            "course_id": self.course_id,
            "institution_id": self.institution_id,
            "sha256": self.sha256,
            "declared_kind": self.declared_kind,
            "confirmed_kind": self.confirmed_kind,
            "indexed": self.indexed,
            "indexed_doc_ids": self.indexed_doc_ids,
            "duplicate_of": self.duplicate_of,
            "replaced_doc_id": self.replaced_doc_id,
            "parsed": self.parsed.as_dict() if self.parsed else None,
            "classification": self.classification.as_dict() if self.classification else None,
            "error": self.error,
            "warnings": self.warnings,
            "storage_ref": self.storage_ref,
        }
