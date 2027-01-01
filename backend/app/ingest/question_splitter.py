"""Owner: P3 - Structure-aware segmentation of parsed question papers."""

from __future__ import annotations

from typing import Any

from app.ingest.question_extract import (
    classify_question_type,
    extract_marks,
    extract_outcomes,
    extract_time_minutes,
    strip_metadata_tokens,
)
from app.ingest.question_patterns import (
    CASE_STUDY_RE,
    CODE_FENCE,
    CODE_LINE,
    DURATION_RE,
    MAX_MARKS_RE,
    OPTIONAL_RE,
    OR_LINE,
    SECTION_RE,
    looks_like_instruction,
    match_question_start,
    split_embedded_markers,
)
from app.ingest.question_schemas import (
    ExtractionResult,
    PaperMetadata,
    QuestionRecord,
    validate_question_record,
)
from app.ingest.schemas import ParsedDocument


def _as_parsed(parsed: ParsedDocument | dict[str, Any]) -> ParsedDocument:
    if isinstance(parsed, ParsedDocument):
        return parsed
    from app.ingest.schemas import ParsedBlock, ParsedPage

    payload = parsed or {}
    blocks = [ParsedBlock(**block) for block in payload.get("blocks") or []]
    pages = []
    for page in payload.get("pages") or []:
        pages.append(
            ParsedPage(
                page=page.get("page"),
                text=page.get("text") or "",
                blocks=[ParsedBlock(**block) for block in page.get("blocks") or []],
                extraction=page.get("extraction") or "text_layer",
                ocr_required=bool(page.get("ocr_required")),
                ocr_succeeded=page.get("ocr_succeeded"),
            )
        )
    return ParsedDocument(
        source=payload.get("source") or "",
        format=payload.get("format") or "",
        markdown=payload.get("markdown") or "",
        blocks=blocks,
        pages=pages,
        page_count=payload.get("page_count"),
        ocr_pages=list(payload.get("ocr_pages") or []),
        text_layer_pages=list(payload.get("text_layer_pages") or []),
        failed_pages=list(payload.get("failed_pages") or []),
        warnings=list(payload.get("warnings") or []),
        metadata=dict(payload.get("metadata") or {}),
    )


def _iter_units(parsed: ParsedDocument) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    blocks = parsed.blocks or []
    if not blocks:
        for page in parsed.pages:
            for line in (page.text or "").splitlines():
                units.append({"text": line, "page": page.page, "kind": "paragraph"})
        if not units and parsed.markdown:
            for line in parsed.markdown.splitlines():
                units.append({"text": line, "page": None, "kind": "paragraph"})
        return _expand_units(units)

    for block in blocks:
        text = block.text or ""
        if block.kind == "table":
            units.append({"text": text, "page": block.page, "kind": "table"})
            continue
        lines = text.splitlines() or [text]
        for line in lines:
            pieces = split_embedded_markers(line) if block.kind != "table" else [line]
            for piece in pieces:
                units.append({"text": piece, "page": block.page, "kind": block.kind})
    return _expand_units(units)


def _expand_units(units: list[dict[str, Any]]) -> list[dict[str, Any]]:
    expanded: list[dict[str, Any]] = []
    for unit in units:
        if unit["kind"] == "table":
            expanded.append(unit)
            continue
        pieces = split_embedded_markers(unit["text"])
        if not pieces:
            expanded.append(unit)
            continue
        for piece in pieces:
            expanded.append({**unit, "text": piece})
    return expanded


def _paper_metadata(lines: list[str]) -> PaperMetadata:
    paper = PaperMetadata()
    blob = "\n".join(lines)
    marks = MAX_MARKS_RE.search(blob)
    if marks:
        paper.declared_total_marks = float(marks.group(1))
    duration = DURATION_RE.search(blob)
    if duration:
        amount = int(duration.group(1))
        unit = duration.group(2).lower()
        paper.duration_minutes = amount * 60 if unit.startswith("h") else amount
    for line in lines:
        if line.lower().startswith("course"):
            paper.course = line.split(":", 1)[-1].strip() or line
        if not paper.title and line and not looks_like_instruction(line):
            paper.title = line
    paper.instructions = [line for line in lines if line.strip()]
    return paper


def _new_record(
    *,
    index: int,
    start: dict[str, str],
    page: int | None,
    source: str,
    doc_id: str,
    section: str | None,
    shared_context: str | None,
    optional: bool,
) -> QuestionRecord:
    body = start.get("body") or ""
    record = QuestionRecord(
        id=f"q{index}",
        text=body,
        number=start["number"],
        page=page,
        pages=[page] if page is not None else [],
        source=source,
        doc_id=doc_id,
        original_text=body,
        numbering_style=start["style"],
        optional=optional,
        section=section,
        shared_context=shared_context,
        extraction_method="deterministic",
    )
    return record


def _close_record(record: QuestionRecord, lines: list[str]) -> QuestionRecord:
    original = "\n".join(line for line in lines if line is not None).strip()
    record.original_text = original
    record.outcomes = extract_outcomes(original)
    record.marks = extract_marks(original)
    record.time_minutes = extract_time_minutes(original)
    record.type = classify_question_type(original)
    body = strip_metadata_tokens(original)
    # Drop the leading number token from solver-facing text when present.
    start = match_question_start(body.splitlines()[0] if body else "")
    if start and start.get("body"):
        remainder = "\n".join([start["body"], *body.splitlines()[1:]]).strip()
        record.text = remainder or body
    else:
        record.text = body or original
    if record.type is None:
        record.needs_review = True
        record.review_flags.append("unknown_type")
    if record.marks is None:
        record.needs_review = True
        record.review_flags.append("missing_marks")
    if not record.number:
        record.needs_review = True
        record.review_flags.append("missing_number")
    validate_question_record(record.as_contract() | {"id": record.id, "text": record.text or record.original_text})
    if not record.text:
        record.text = record.original_text
    return record


def split_questions(
    parsed: ParsedDocument | dict[str, Any],
    *,
    source: str | None = None,
    doc_id: str = "",
) -> ExtractionResult:
    document = _as_parsed(parsed)
    units = _iter_units(document)
    paper_lines: list[str] = []
    questions: list[QuestionRecord] = []
    current: QuestionRecord | None = None
    current_lines: list[str] = []
    unmatched: list[str] = []
    warnings: list[dict[str, Any]] = []
    shared_context: str | None = None
    section: str | None = None
    optional_section = False
    in_code = False
    started = False
    pending_or = False
    or_counter = 0
    parent_by_number: dict[str, str] = {}
    last_main: QuestionRecord | None = None
    last_sub: QuestionRecord | None = None

    def flush() -> None:
        nonlocal current, current_lines
        if current is None:
            return
        closed = _close_record(current, current_lines)
        questions.append(closed)
        current = None
        current_lines = []

    for unit in units:
        raw = unit["text"]
        line = (raw or "").rstrip()
        stripped = line.strip()
        page = unit["page"]
        if "```" in stripped:
            fence_count = stripped.count("```")
            if fence_count % 2 == 1:
                in_code = not in_code
            if current is not None:
                current_lines.append(stripped)
            elif stripped:
                unmatched.append(stripped)
            continue
        if in_code or (current is not None and CODE_LINE.match(line) and not match_question_start(stripped)):
            if current is not None:
                current_lines.append(line)
                if page is not None and page not in current.pages:
                    current.pages.append(page)
            elif stripped:
                unmatched.append(stripped)
            continue

        if not stripped:
            if current is not None:
                current_lines.append("")
            continue

        section_match = SECTION_RE.match(stripped)
        if section_match and not match_question_start(stripped):
            flush()
            section = f"Section {section_match.group(1).upper()}"
            optional_section = bool(OPTIONAL_RE.search(stripped))
            paper_lines.append(stripped)
            continue

        if OR_LINE.match(stripped):
            flush()
            pending_or = True
            if questions:
                or_counter += 1
                group = f"or-{or_counter}"
                questions[-1].or_group = group
                questions[-1].optional = True
            continue

        start = match_question_start(stripped)
        if start and not started and start["level"] == "main" and looks_like_instruction(stripped) and start["style"] == "numeric_dot":
            paper_lines.append(stripped)
            continue

        # A wrapped line can end with an operator or hyphen. The next numeric token
        # is then a continuation of the current item, not a new question.
        if (
            start
            and current is not None
            and start["style"] == "numeric_dot"
            and current_lines
            and current_lines[-1].rstrip()[-1:] in {"-", "+", "*", "/", "=", "<", ">"}
        ):
            start = None

        if start:
            started = True
            flush()
            current = _new_record(
                index=len(questions) + 1,
                start=start,
                page=page,
                source=source or document.source,
                doc_id=doc_id,
                section=section,
                shared_context=shared_context,
                optional=optional_section or pending_or,
            )
            current_lines = [stripped]
            if pending_or:
                or_counter += 0 if questions and questions[-1].or_group else 1
                group = questions[-1].or_group if questions and questions[-1].or_group else f"or-{or_counter or 1}"
                current.or_group = group
                current.optional = True
                pending_or = False
            if start["level"] == "main":
                last_main = current
                last_sub = None
                parent_by_number[start["number"]] = current.id
            else:
                parent_number = start.get("parent_number") or (last_main.number if last_main else "")
                parent_id = parent_by_number.get(parent_number) or (last_main.id if last_main else None)
                if (
                    start["level"] == "nested"
                    and last_sub is not None
                    and last_sub.numbering_style in {"letter_paren", "letter_dot", "numeric_sub"}
                ):
                    parent_id = last_sub.id
                current.parent_id = parent_id
                if start["level"] in {"sub", "nested"}:
                    last_sub = current if start["level"] == "sub" else last_sub
                    if start["level"] == "sub":
                        last_sub = current
                    if parent_number and start["number"] != parent_number and not str(start["number"]).startswith("("):
                        current.number = start["number"] if "(" in start["number"] else f"{parent_number}({start['number']})"
            continue

        if not started:
            if CASE_STUDY_RE.match(stripped):
                shared_context = stripped
            paper_lines.append(stripped)
            continue

        if CASE_STUDY_RE.match(stripped):
            shared_context = stripped if shared_context is None else f"{shared_context}\n{stripped}"
            if current is not None:
                current.shared_context = shared_context
                current_lines.append(stripped)
            else:
                unmatched.append(stripped)
            continue

        if current is None:
            unmatched.append(stripped)
            warnings.append({"code": "unmatched_content", "message": "Content found outside a numbered question.", "text": stripped})
            continue

        current_lines.append(line if unit["kind"] == "table" else stripped)
        if page is not None and page not in current.pages:
            current.pages.append(page)
            if current.page is None:
                current.page = page

    flush()

    if unmatched:
        leftover = "\n".join(unmatched).strip()
        questions.append(
            QuestionRecord(
                id=f"q{len(questions) + 1}",
                text=leftover,
                original_text=leftover,
                source=source or document.source,
                doc_id=doc_id,
                needs_review=True,
                review_flags=["unmatched_content", "missing_number"],
                extraction_method="deterministic",
            )
        )
        warnings.append(
            {
                "code": "unmatched_content",
                "message": "Unnumbered content was preserved as a review item and was not dropped.",
            }
        )

    if not questions and (document.markdown or "").strip():
        blob = document.markdown.strip()
        questions.append(
            QuestionRecord(
                id="q1",
                text=blob,
                original_text=blob,
                source=source or document.source,
                doc_id=doc_id,
                needs_review=True,
                review_flags=["ambiguous_document", "missing_number"],
                extraction_method="deterministic",
            )
        )
        warnings.append(
            {
                "code": "ambiguous_document",
                "message": "No numbered questions were found; the full extract was kept for faculty review.",
            }
        )

    by_id = {question.id: question for question in questions}
    for question in questions:
        if question.parent_id and question.parent_id in by_id:
            parent = by_id[question.parent_id]
            if question.id not in parent.children_ids:
                parent.children_ids.append(question.id)

    paper = _paper_metadata(paper_lines)
    return ExtractionResult(
        questions=questions,
        paper=paper,
        warnings=warnings,
        unmatched_content=unmatched,
        extraction_method="deterministic",
    )
