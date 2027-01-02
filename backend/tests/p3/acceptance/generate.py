"""Owner: P3 - Generate acceptance documents and write independent ground truth first."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from tests.p3.acceptance.catalog import (
    COURSES,
    INSTITUTIONS,
    EXPANDED_PAPERS,
    EXPANDED_QUESTION_GROUND_TRUTH,
    KEYS,
    NOTES,
    PAPERS,
    QUESTION_GROUND_TRUTH,
    RIVERTON_NOTES,
    SYLLABI,
    corrected_retrieval_queries,
    development_relevance_queries,
    holdout_retrieval_queries,
    independent_holdout_queries,
    paraphrase_retrieval_queries,
    program_maps,
    retrieval_queries,
    student_profiles,
    syllabus_pages,
)

ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"
GENERATED = ROOT / "generated"
GROUND_TRUTH = ROOT / "ground_truth"


def _font(name: str, size: int):
    candidates = [
        f"/System/Library/Fonts/Supplemental/{name}.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _wrap_line(line: str, width: int) -> list[str]:
    text = line or ""
    if len(text) <= width:
        return [text]
    words = text.split()
    rows: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                rows.append(current)
            current = word
    if current:
        rows.append(current)
    return rows or [text]


def write_pages_pdf(path: Path, pages: list[list[str]], *, table: list[list[str]] | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=letter)
    for index, page in enumerate(pages):
        y = 740
        for line in page:
            font = "Times-Bold" if line.isupper() or line.startswith("Q") or line.startswith("UNIT") else "Times-Roman"
            c.setFont(font, 13 if font.endswith("Bold") else 11)
            for wrapped in _wrap_line(line, 95):
                c.drawString(54, y, wrapped)
                y -= 16
                if y < 54:
                    c.showPage()
                    y = 740
                    c.setFont(font, 13 if font.endswith("Bold") else 11)
        if table and index == 0:
            x0, y0, col_w, row_h = 54, y - 20, 180, 22
            rows = len(table)
            cols = len(table[0])
            for r in range(rows + 1):
                c.line(x0, y0 - r * row_h, x0 + cols * col_w, y0 - r * row_h)
            for col in range(cols + 1):
                c.line(x0 + col * col_w, y0, x0 + col * col_w, y0 - rows * row_h)
            for r, row in enumerate(table):
                for col, value in enumerate(row):
                    c.setFont("Times-Bold" if r == 0 else "Times-Roman", 10)
                    c.drawString(x0 + col * col_w + 6, y0 - r * row_h - 15, value)
        c.showPage()
    c.save()
    return path


def write_docx(path: Path, pages: list[list[str]], *, heading: str | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = Document()
    lines = [line for page in pages for line in page]
    if heading or (lines and lines[0].isupper()):
        document.add_heading(heading or lines[0], level=1)
        body = lines[1:] if not heading else lines
    else:
        body = lines
    for line in body:
        document.add_paragraph(line)
    document.save(str(path))
    return path


def _scan_image(path: Path, lines: list[str], *, paper: bool = False) -> Path:
    image = Image.new("RGB", (1275, 1650), "white")
    draw = ImageDraw.Draw(image)
    title_font = _font("Arial Bold", 40 if paper else 48)
    body_font = _font("Arial", 26 if paper else 34)
    draw.text((70, 70), lines[0][:70], fill="black", font=title_font)
    y = 150
    step = 42 if paper else 64
    width = 62 if paper else 52
    for line in lines[1:]:
        for wrapped in _wrap_line(line, width):
            draw.text((70, y), wrapped, fill="black", font=body_font)
            y += step
            if y > 1550:
                break
    image.save(path)
    return path


def write_scan_pdf(path: Path, pages: list[list[str]], *, paper: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = PdfWriter()
    temp_paths: list[Path] = []
    for index, lines in enumerate(pages):
        image_path = path.with_name(f"{path.stem}_p{index + 1}.png")
        pdf_path = path.with_name(f"{path.stem}_p{index + 1}.pdf")
        _scan_image(image_path, lines, paper=paper)
        c = canvas.Canvas(str(pdf_path), pagesize=letter)
        c.drawImage(ImageReader(str(image_path)), 0, 0, width=letter[0], height=letter[1])
        c.save()
        writer.add_page(PdfReader(str(pdf_path)).pages[0])
        temp_paths.extend([image_path, pdf_path])
    with path.open("wb") as handle:
        writer.write(handle)
    for item in temp_paths:
        item.unlink(missing_ok=True)
    return path


def write_mixed_pdf(path: Path, pages: list[list[str]]) -> Path:
    text_pdf = path.with_name(path.stem + "_text.pdf")
    scan_pdf = path.with_name(path.stem + "_scan.pdf")
    write_pages_pdf(text_pdf, [pages[0]])
    write_scan_pdf(scan_pdf, [pages[1] if len(pages) > 1 else pages[0]])
    writer = PdfWriter()
    writer.add_page(PdfReader(str(text_pdf)).pages[0])
    writer.add_page(PdfReader(str(scan_pdf)).pages[0])
    with path.open("wb") as handle:
        writer.write(handle)
    text_pdf.unlink(missing_ok=True)
    scan_pdf.unlink(missing_ok=True)
    return path


def write_simple_pdf(path: Path, heading: str, body: str) -> Path:
    return write_pages_pdf(path, [[heading, body]])


def write_ground_truth() -> None:
    GROUND_TRUTH.mkdir(parents=True, exist_ok=True)
    payload = {
        "labelled_before_system_run": True,
        "institutions": INSTITUTIONS,
        "courses": COURSES,
        "syllabi": SYLLABI,
        "notes": [
            {
                "doc_key": item["doc_key"],
                "filename": item["filename"],
                "course_id": item["course_id"],
                "format": item["format"],
                "token": item["token"],
                "heading": item.get("heading"),
                "page_count": len(item["pages"]),
            }
            for item in NOTES
        ],
        "questions": QUESTION_GROUND_TRUTH,
        "expanded_questions": EXPANDED_QUESTION_GROUND_TRUTH,
        "retrieval_queries": retrieval_queries(),
        "holdout_retrieval_queries": holdout_retrieval_queries(),
        "paraphrase_retrieval_queries": paraphrase_retrieval_queries(),
        "corrected_retrieval_queries": corrected_retrieval_queries(),
        "development_relevance_queries": development_relevance_queries(),
        "independent_holdout_queries": independent_holdout_queries(),
        "students": student_profiles(),
        "program_maps": program_maps(),
        "keys": [{"filename": item["filename"], "kind": item["kind"], "token": item["token"]} for item in KEYS],
        "disclaimer": "Independent labels authored from source academic content. Synthetic and fictional.",
    }
    (GROUND_TRUTH / "labels.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (GROUND_TRUTH / "retrieval_queries.json").write_text(
        json.dumps(retrieval_queries(), indent=2), encoding="utf-8"
    )
    (GROUND_TRUTH / "holdout_retrieval_queries.json").write_text(
        json.dumps(holdout_retrieval_queries(), indent=2), encoding="utf-8"
    )
    (GROUND_TRUTH / "paraphrase_retrieval_queries.json").write_text(
        json.dumps(paraphrase_retrieval_queries(), indent=2), encoding="utf-8"
    )
    (GROUND_TRUTH / "corrected_retrieval_queries.json").write_text(
        json.dumps(corrected_retrieval_queries(), indent=2), encoding="utf-8"
    )
    (GROUND_TRUTH / "development_relevance_queries.json").write_text(
        json.dumps(development_relevance_queries(), indent=2), encoding="utf-8"
    )
    (GROUND_TRUTH / "independent_holdout_queries.json").write_text(
        json.dumps(independent_holdout_queries(), indent=2), encoding="utf-8"
    )
    (GROUND_TRUTH / "questions.json").write_text(json.dumps(QUESTION_GROUND_TRUTH, indent=2), encoding="utf-8")
    (GROUND_TRUTH / "expanded_questions.json").write_text(
        json.dumps(EXPANDED_QUESTION_GROUND_TRUTH, indent=2), encoding="utf-8"
    )
    (GROUND_TRUTH / "students.json").write_text(json.dumps(student_profiles(), indent=2), encoding="utf-8")


def generate_documents() -> dict[str, Path]:
    GENERATED.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for course_id in COURSES:
        path = GENERATED / f"{course_id}-syllabus.pdf"
        write_pages_pdf(path, syllabus_pages(course_id))
        written[f"syllabus:{course_id}"] = path
    for item in NOTES:
        path = GENERATED / item["filename"]
        fmt = item["format"]
        if fmt == "docx":
            write_docx(path, item["pages"], heading=item.get("heading"))
        elif fmt == "scan":
            write_scan_pdf(path, item["pages"])
        elif fmt == "mixed":
            write_mixed_pdf(path, item["pages"])
        elif fmt == "pdf_table":
            write_pages_pdf(path, item["pages"], table=item.get("table"))
        else:
            write_pages_pdf(path, item["pages"])
        written[item["doc_key"]] = path
    riverton = GENERATED / RIVERTON_NOTES["filename"]
    write_pages_pdf(riverton, RIVERTON_NOTES["pages"])
    written[RIVERTON_NOTES["doc_key"]] = riverton
    for course_id, paper in PAPERS.items():
        path = GENERATED / paper["filename"]
        if paper["format"] == "docx":
            write_docx(path, paper["pages"], heading=paper["pages"][0][0])
        elif paper["format"] == "scan":
            write_scan_pdf(path, paper["pages"], paper=True)
        else:
            write_pages_pdf(path, paper["pages"])
        written[f"paper:{course_id}"] = path
    for course_id, paper in EXPANDED_PAPERS.items():
        path = GENERATED / paper["filename"]
        write_pages_pdf(path, paper["pages"])
        written[f"expanded:{course_id}"] = path
    for item in KEYS:
        path = GENERATED / item["filename"]
        write_simple_pdf(path, item["kind"].replace("_", " ").title(), item["body"])
        written[item["filename"]] = path
    malformed = GENERATED / "malformed.pdf"
    malformed.write_bytes(b"%PDF-1.4\nthis is not a valid pdf body")
    written["malformed"] = malformed
    unsupported = GENERATED / "notes.txt"
    unsupported.write_text("plain text is not accepted", encoding="utf-8")
    written["unsupported"] = unsupported
    disguised = GENERATED / "disguised.pdf"
    disguised.write_bytes(b"not a pdf at all")
    written["disguised"] = disguised
    oversized = GENERATED / "oversized.pdf"
    oversized.write_bytes(b"%PDF-1.4\n" + b"A" * 256)
    written["oversized"] = oversized
    lifecycle_v1 = GENERATED / "lifecycle-notes-v1.pdf"
    write_pages_pdf(
        lifecycle_v1,
        [["LIFECYCLE NOTES", "LIFECYCLE_OLD_TOKEN original faculty notes before replacement."]],
    )
    written["lifecycle_v1"] = lifecycle_v1
    replacement = GENERATED / "lifecycle-notes-v2.pdf"
    write_pages_pdf(
        replacement,
        [["LIFECYCLE NOTES", "DSA_SEARCH_REPLACED_TOKEN revised notes after faculty replacement."]],
    )
    written["replacement"] = replacement
    return written


def generate_all() -> dict[str, Path]:
    write_ground_truth()
    return generate_documents()


if __name__ == "__main__":
    write_ground_truth()
    files = generate_documents()
    print(f"Wrote ground truth to {GROUND_TRUTH}")
    print(f"Generated {len(files)} files under {GENERATED}")
