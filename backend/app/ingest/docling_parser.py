"""Owner: P3 - PDF/DOCX parsing with Docling, preserving structure and PDF pages."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.ingest.errors import ExtractionError, IngestError
from app.ingest.ocr import (
    PdfInspection,
    assert_ocr_available,
    collect_ocr_failures,
    inspect_pdf_text_layer,
    ocr_engine_name,
)
from app.ingest.schemas import ParsedBlock, ParsedDocument, ParsedPage

_CONVERTERS: dict[bool, Any] = {}

_HEADING_LABELS = {"title", "section_header", "heading"}
_TABLE_LABELS = {"table", "document_index"}
_LIST_LABELS = {"list_item", "list"}
_SKIP_LABELS = {"picture", "page_header", "page_footer", "caption"}


def _pdf_converter(enable_ocr: bool):
    cached = _CONVERTERS.get(enable_ocr)
    if cached is not None:
        return cached
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        OcrMode,
        PdfPipelineOptions,
        RapidOcrOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions()
    options.do_ocr = enable_ocr
    options.do_table_structure = True
    if enable_ocr:
        # FULL_PAGE is required for image-only pages; DEFAULT left mixed scans garbled.
        options.ocr_options = RapidOcrOptions(mode=OcrMode.FULL_PAGE)
    converter = DocumentConverter(
        allowed_formats=[InputFormat.PDF, InputFormat.DOCX],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
    )
    _CONVERTERS[enable_ocr] = converter
    return converter


def _docx_converter():
    cached = _CONVERTERS.get("docx")
    if cached is not None:
        return cached
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter

    converter = DocumentConverter(allowed_formats=[InputFormat.PDF, InputFormat.DOCX])
    _CONVERTERS["docx"] = converter
    return converter


def _item_pages(item: Any) -> list[int]:
    pages: list[int] = []
    for prov in getattr(item, "prov", None) or []:
        page_no = getattr(prov, "page_no", None)
        if isinstance(page_no, int) and page_no > 0:
            pages.append(page_no)
    return pages


def _item_text(item: Any, document: Any) -> str:
    label = str(getattr(item, "label", "") or "").lower()
    if (label in _TABLE_LABELS or type(item).__name__ in {"TableItem", "DocumentIndex"}) and hasattr(item, "export_to_markdown"):
        try:
            return str(item.export_to_markdown(document) or "").strip()
        except TypeError:
            return str(item.export_to_markdown() or "").strip()
    text = str(getattr(item, "text", "") or "").strip()
    if label in _HEADING_LABELS and text:
        level = int(getattr(item, "level", 1) or 1)
        hashes = "#" * min(max(level, 1), 6)
        return f"{hashes} {text}"
    if label in _LIST_LABELS and text:
        marker = str(getattr(item, "marker", "") or "").strip()
        enumerated = bool(getattr(item, "enumerated", False))
        if enumerated and marker:
            prefix = marker if marker.endswith((".", ")")) else f"{marker}."
            if not text.startswith(prefix):
                return f"{prefix} {text}".strip()
        if not text.startswith(("-", "*", "•")):
            return f"- {text}"
    return text


def _block_kind(item: Any) -> str:
    label = str(getattr(item, "label", "") or "").lower()
    name = type(item).__name__
    if label in _HEADING_LABELS or name == "SectionHeaderItem":
        return "heading"
    if label in _TABLE_LABELS or name in {"TableItem", "DocumentIndex"}:
        return "table"
    if label in _LIST_LABELS:
        return "list_item"
    return "paragraph"


def _conversion_errors(result: Any) -> list[str]:
    messages: list[str] = []
    for error in getattr(result, "errors", None) or []:
        messages.append(str(getattr(error, "error_message", error)))
    return messages


def _convert(path: Path, *, enable_ocr: bool, fmt: str):
    converter = _pdf_converter(enable_ocr) if fmt == "pdf" else _docx_converter()
    try:
        result = converter.convert(str(path), raises_on_error=False)
    except Exception as exc:
        raise ExtractionError(
            "extraction_failed",
            f"Docling failed to convert {path.name}: {exc}",
            details={"source": path.name},
        ) from exc

    status = str(getattr(result, "status", "")).lower()
    errors = _conversion_errors(result)
    if result.document is None or "fail" in status or "skip" in status:
        raise ExtractionError(
            "extraction_failed",
            errors[0] if errors else f"Docling could not parse {path.name}.",
            details={"source": path.name, "status": str(result.status), "errors": errors},
        )
    return result


def _blocks_from_document(document: Any, *, fmt: str) -> list[ParsedBlock]:
    blocks: list[ParsedBlock] = []
    for item, level in document.iterate_items():
        label = str(getattr(item, "label", "") or "").lower()
        if label in _SKIP_LABELS:
            continue
        text = _item_text(item, document)
        if not text:
            continue
        pages = _item_pages(item)
        # DOCX pagination is not reliable; never invent page numbers.
        page = pages[0] if fmt == "pdf" and pages else None
        blocks.append(
            ParsedBlock(
                kind=_block_kind(item),
                text=text,
                page=page,
                level=int(level) if level is not None else None,
            )
        )
    return blocks


def _markdown_from_blocks(blocks: list[ParsedBlock]) -> str:
    return "\n\n".join(block.text for block in blocks if block.text).strip()


def _pages_from_blocks(
    blocks: list[ParsedBlock],
    *,
    fmt: str,
    inspection: PdfInspection | None,
) -> list[ParsedPage]:
    if fmt != "pdf":
        return [
            ParsedPage(
                page=None,
                text=_markdown_from_blocks(blocks),
                blocks=blocks,
                extraction="docx",
            )
        ]

    grouped: dict[int, list[ParsedBlock]] = {}
    unpaged: list[ParsedBlock] = []
    for block in blocks:
        if block.page is None:
            unpaged.append(block)
        else:
            grouped.setdefault(block.page, []).append(block)

    page_numbers = sorted(grouped)
    if inspection:
        page_numbers = sorted(set(page_numbers) | {page.page for page in inspection.pages})

    pages: list[ParsedPage] = []
    ocr_pages = set(inspection.ocr_pages) if inspection else set()
    for page_no in page_numbers:
        page_blocks = grouped.get(page_no, [])
        text = _markdown_from_blocks(page_blocks)
        needs_ocr = page_no in ocr_pages
        pages.append(
            ParsedPage(
                page=page_no,
                text=text,
                blocks=page_blocks,
                extraction="ocr" if needs_ocr else "text_layer",
                ocr_required=needs_ocr,
                ocr_succeeded=(bool(text.strip()) if needs_ocr else None),
            )
        )
    if unpaged:
        pages.append(
            ParsedPage(
                page=None,
                text=_markdown_from_blocks(unpaged),
                blocks=unpaged,
                extraction="unpaged",
            )
        )
    return pages


def parse_document(path: str | Path, *, source: str | None = None) -> ParsedDocument:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix not in {".pdf", ".docx"}:
        raise IngestError(
            "unsupported_type",
            f"Unsupported document type {suffix or '<none>'}. Use PDF or DOCX.",
            details={"source": source or file_path.name},
        )

    inspection = inspect_pdf_text_layer(file_path) if suffix == ".pdf" else None
    enable_ocr = bool(inspection and inspection.requires_ocr)
    if inspection:
        assert_ocr_available(inspection)

    result = _convert(file_path, enable_ocr=enable_ocr, fmt=suffix[1:])
    document = result.document
    blocks = _blocks_from_document(document, fmt=suffix[1:])
    pages = _pages_from_blocks(blocks, fmt=suffix[1:], inspection=inspection)
    markdown = _markdown_from_blocks(blocks) or str(document.export_to_markdown() or "").strip()

    failed_pages: list[dict[str, Any]] = []
    warnings: list[str] = []
    if inspection:
        extracted = {page.page: page.text for page in pages if page.page is not None}
        failed_pages = collect_ocr_failures(inspection, extracted)
        if inspection.mixed:
            warnings.append(
                "Mixed PDF: text-layer pages were read programmatically and scanned pages used OCR."
            )
        if failed_pages and len(failed_pages) == inspection.page_count:
            raise ExtractionError(
                "ocr_failed",
                "OCR failed for every scanned page; no usable text was extracted.",
                details={"failed_pages": failed_pages, "engine": ocr_engine_name()},
            )
        if failed_pages:
            warnings.append(
                "OCR failed on pages: "
                + ", ".join(str(item["page"]) for item in failed_pages)
            )

    if not markdown.strip():
        raise ExtractionError(
            "empty_extraction",
            f"No usable text could be extracted from {source or file_path.name}.",
            details={"source": source or file_path.name, "failed_pages": failed_pages},
        )

    metadata = {
        "source": source or file_path.name,
        "format": suffix[1:],
        "page_count": inspection.page_count if inspection else None,
        "ocr_engine": ocr_engine_name() if enable_ocr else None,
        "ocr_enabled": enable_ocr,
        "mixed_pdf": bool(inspection and inspection.mixed),
        "docling_status": str(result.status),
    }
    return ParsedDocument(
        source=source or file_path.name,
        format=suffix[1:],
        markdown=markdown,
        blocks=blocks,
        pages=pages,
        page_count=inspection.page_count if inspection else None,
        ocr_pages=list(inspection.ocr_pages) if inspection else [],
        text_layer_pages=list(inspection.text_layer_pages) if inspection else [],
        failed_pages=failed_pages,
        warnings=warnings,
        metadata=metadata,
    )
