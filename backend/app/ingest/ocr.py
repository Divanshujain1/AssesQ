"""Owner: P3 - Detect scanned PDF pages and report OCR extraction failures."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.ingest.config import MIN_TEXT_LAYER_CHARS
from app.ingest.errors import ExtractionError, IngestError


@dataclass
class PageTextLayer:
    page: int
    char_count: int
    needs_ocr: bool
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "char_count": self.char_count,
            "needs_ocr": self.needs_ocr,
            "error": self.error,
        }


@dataclass
class PdfInspection:
    page_count: int
    pages: list[PageTextLayer] = field(default_factory=list)
    encrypted: bool = False

    @property
    def ocr_pages(self) -> list[int]:
        return [page.page for page in self.pages if page.needs_ocr]

    @property
    def text_layer_pages(self) -> list[int]:
        return [page.page for page in self.pages if not page.needs_ocr]

    @property
    def requires_ocr(self) -> bool:
        return bool(self.ocr_pages)

    @property
    def mixed(self) -> bool:
        return bool(self.ocr_pages) and bool(self.text_layer_pages)

    def as_dict(self) -> dict[str, Any]:
        return {
            "page_count": self.page_count,
            "pages": [page.as_dict() for page in self.pages],
            "ocr_pages": self.ocr_pages,
            "text_layer_pages": self.text_layer_pages,
            "requires_ocr": self.requires_ocr,
            "mixed": self.mixed,
            "encrypted": self.encrypted,
        }


def ocr_engine_name() -> str:
    try:
        import rapidocr  # noqa: F401

        return "docling-rapidocr"
    except Exception:
        return "unavailable"


def inspect_pdf_text_layer(path: str | Path) -> PdfInspection:
    try:
        from pypdf import PdfReader
    except Exception as exc:  # pragma: no cover - dependency guard
        raise IngestError("dependency_missing", "pypdf is required to inspect PDF text layers.") from exc

    pdf_path = Path(path)
    try:
        reader = PdfReader(str(pdf_path))
    except Exception as exc:
        raise IngestError(
            "malformed_document",
            f"PDF could not be opened: {exc}",
            details={"source": pdf_path.name},
        ) from exc

    if getattr(reader, "is_encrypted", False):
        try:
            unlocked = reader.decrypt("")
        except Exception:
            unlocked = 0
        if not unlocked:
            raise IngestError(
                "encrypted_document",
                "Encrypted PDFs are not supported.",
                details={"source": pdf_path.name},
            )

    pages: list[PageTextLayer] = []
    for index, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
            char_count = len(text.strip())
            pages.append(
                PageTextLayer(
                    page=index,
                    char_count=char_count,
                    needs_ocr=char_count < MIN_TEXT_LAYER_CHARS,
                )
            )
        except Exception as exc:
            pages.append(
                PageTextLayer(
                    page=index,
                    char_count=0,
                    needs_ocr=True,
                    error=f"Text-layer inspection failed: {exc}",
                )
            )

    if not pages:
        raise IngestError(
            "malformed_document",
            "PDF contains no pages.",
            details={"source": pdf_path.name},
        )
    return PdfInspection(page_count=len(pages), pages=pages, encrypted=False)


def assert_ocr_available(inspection: PdfInspection) -> None:
    if inspection.requires_ocr and ocr_engine_name() == "unavailable":
        raise ExtractionError(
            "ocr_unavailable",
            "This PDF has scanned pages, but no OCR engine is installed.",
            details={"ocr_pages": inspection.ocr_pages, "engine": ocr_engine_name()},
        )


def collect_ocr_failures(
    inspection: PdfInspection,
    extracted_pages: dict[int, str],
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for page in inspection.pages:
        if not page.needs_ocr:
            continue
        text = (extracted_pages.get(page.page) or "").strip()
        if len(text) < MIN_TEXT_LAYER_CHARS:
            failures.append(
                {
                    "page": page.page,
                    "code": "ocr_failed",
                    "message": (
                        f"OCR produced no usable text for scanned page {page.page}."
                    ),
                    "inspection_error": page.error,
                }
            )
    return failures
