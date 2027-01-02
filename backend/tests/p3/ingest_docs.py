"""Owner: P3 - Real PDF/DOCX fixtures for ingestion tests."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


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


def write_notes_pdf(path: Path) -> Path:
    c = canvas.Canvas(str(path), pagesize=letter)
    c.setFont("Times-Bold", 16)
    c.drawString(72, 720, "Binary Search Notes")
    c.setFont("Times-Roman", 12)
    c.drawString(72, 690, "PAGEONE_TOKEN binary search requires a sorted array.")
    c.drawString(72, 670, "The invariant keeps the target inside the remaining interval.")
    c.showPage()
    c.setFont("Times-Bold", 16)
    c.drawString(72, 720, "Search Complexity")
    c.setFont("Times-Roman", 12)
    c.drawString(72, 690, "PAGETWO_TOKEN each comparison halves the remaining interval.")
    c.save()
    return path


def write_table_pdf(path: Path) -> Path:
    c = canvas.Canvas(str(path), pagesize=letter)
    c.setFont("Times-Bold", 16)
    c.drawString(72, 720, "Complexity Table")
    data = [
        ["Algorithm", "Complexity"],
        ["Binary search", "O(log n)"],
        ["Merge sort", "O(n log n)"],
    ]
    x0, y0, col_w, row_h = 72, 660, 160, 24
    rows = len(data)
    for r in range(rows + 1):
        y = y0 - r * row_h
        c.line(x0, y, x0 + 2 * col_w, y)
    for col in range(3):
        x = x0 + col * col_w
        c.line(x, y0, x, y0 - rows * row_h)
    for r, row in enumerate(data):
        for col, value in enumerate(row):
            c.setFont("Times-Bold" if r == 0 else "Times-Roman", 11)
            c.drawString(x0 + col * col_w + 6, y0 - r * row_h - 16, value)
    c.save()
    return path


def write_syllabus_docx(path: Path) -> Path:
    document = Document()
    document.add_heading("DSA Syllabus", level=1)
    document.add_paragraph("DOCX_TOKEN Unit 1 covers arrays and binary search.")
    table = document.add_table(rows=3, cols=2)
    table.cell(0, 0).text = "Unit"
    table.cell(0, 1).text = "Topic"
    table.cell(1, 0).text = "1"
    table.cell(1, 1).text = "Binary search"
    table.cell(2, 0).text = "2"
    table.cell(2, 1).text = "Merge sort"
    document.save(str(path))
    return path


def _scan_image(path: Path, lines: list[str]) -> Path:
    image = Image.new("RGB", (1275, 1650), "white")
    draw = ImageDraw.Draw(image)
    title_font = _font("Arial Bold", 48)
    body_font = _font("Arial", 36)
    draw.text((80, 90), lines[0], fill="black", font=title_font)
    y = 180
    for line in lines[1:]:
        draw.text((80, y), line, fill="black", font=body_font)
        y += 70
    image.save(path)
    return path


def write_scanned_pdf(path: Path, lines: list[str] | None = None) -> Path:
    image_path = path.with_suffix(".png")
    _scan_image(
        image_path,
        lines
        or [
            "SCANNED NOTES PAGE",
            "SCAN_TOKEN_QUICKSORT uses a pivot partition.",
            "Average complexity is n log n.",
        ],
    )
    c = canvas.Canvas(str(path), pagesize=letter)
    c.drawImage(ImageReader(str(image_path)), 0, 0, width=letter[0], height=letter[1])
    c.save()
    return path


def write_blank_scan_pdf(path: Path) -> Path:
    image_path = path.with_suffix(".png")
    Image.new("RGB", (1275, 1650), "white").save(image_path)
    c = canvas.Canvas(str(path), pagesize=letter)
    c.drawImage(ImageReader(str(image_path)), 0, 0, width=letter[0], height=letter[1])
    c.save()
    return path


def write_text_pdf(path: Path, heading: str, body: str) -> Path:
    c = canvas.Canvas(str(path), pagesize=letter)
    c.setFont("Times-Bold", 16)
    c.drawString(72, 720, heading)
    c.setFont("Times-Roman", 12)
    c.drawString(72, 690, body)
    c.save()
    return path


def write_mixed_pdf(path: Path) -> Path:
    text_pdf = path.with_name(path.stem + "_text.pdf")
    scan_pdf = path.with_name(path.stem + "_scan.pdf")
    write_text_pdf(
        text_pdf,
        "TEXT PAGE ONE",
        "MIXED_TEXT_TOKEN merge sort is stable and uses divide and conquer.",
    )
    write_scanned_pdf(
        scan_pdf,
        [
            "SCANNED PAGE TWO",
            "MIXED_SCAN_TOKEN heaps support priority queues.",
            "Insert and extract-min are logarithmic.",
        ],
    )
    writer = PdfWriter()
    for src in (text_pdf, scan_pdf):
        reader = PdfReader(str(src))
        writer.add_page(reader.pages[0])
    with path.open("wb") as handle:
        writer.write(handle)
    return path


def write_kind_pdf(path: Path, token: str, heading: str) -> Path:
    return write_text_pdf(path, heading, f"{token} belongs only to this uploaded document.")


def build_fixture_dir(root: Path) -> dict[str, Path]:
    root.mkdir(parents=True, exist_ok=True)
    files = {
        "notes_pdf": write_notes_pdf(root / "notes.pdf"),
        "table_pdf": write_table_pdf(root / "complexity_table.pdf"),
        "syllabus_docx": write_syllabus_docx(root / "syllabus.docx"),
        "scanned_pdf": write_scanned_pdf(root / "scanned_notes.pdf"),
        "mixed_pdf": write_mixed_pdf(root / "mixed_notes.pdf"),
        "blank_scan_pdf": write_blank_scan_pdf(root / "blank_scan.pdf"),
        "question_pdf": write_kind_pdf(root / "midterm_questions.pdf", "Q PAPER TOKEN", "Question Paper"),
        "answer_pdf": write_kind_pdf(root / "answer_key.pdf", "ANSWER KEY TOKEN", "Answer Key"),
        "hidden_pdf": write_kind_pdf(root / "hidden_tests.pdf", "HIDDEN TEST TOKEN", "Hidden Tests"),
        "replace_v1": write_kind_pdf(root / "replace_v1.pdf", "OLD_REPLACE_TOKEN linear search notes", "Notes V1"),
        "replace_v2": write_kind_pdf(root / "replace_v2.pdf", "NEW_REPLACE_TOKEN binary search notes", "Notes V2"),
    }
    malformed = root / "malformed.pdf"
    malformed.write_bytes(b"%PDF-1.4\nthis is not a valid pdf body")
    files["malformed_pdf"] = malformed
    unsupported = root / "notes.txt"
    unsupported.write_text("plain text is not an accepted ingest format", encoding="utf-8")
    files["unsupported_txt"] = unsupported
    fake_pdf = root / "disguised.pdf"
    fake_pdf.write_bytes(b"not a pdf at all")
    files["disguised_pdf"] = fake_pdf
    return files
