"""Owner: P3 - Real PDF/DOCX university-style question paper fixtures."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def _font(size: int, bold: bool = False):
    name = "Arial Bold.ttf" if bold else "Arial.ttf"
    path = Path("/System/Library/Fonts/Supplemental") / name
    if path.is_file():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def write_lines_pdf(path: Path, pages: list[list[str]]) -> Path:
    c = canvas.Canvas(str(path), pagesize=letter)
    for page in pages:
        y = 740
        for line in page:
            font = "Times-Bold" if line.isupper() or line.startswith("Q") or line.startswith("Section") else "Times-Roman"
            size = 13 if font.endswith("Bold") else 11
            c.setFont(font, size)
            c.drawString(54, y, line[:110])
            y -= 16
            if y < 54:
                break
        c.showPage()
    c.save()
    return path


UNIVERSITY_PAGES = [
    [
        "PUNE INSTITUTE OF TECHNOLOGY",
        "End Semester Examination",
        "Course: Data Structures and Algorithms",
        "Time: 3 Hours                                         Maximum Marks: 40",
        "Instructions:",
        "1. Attempt all questions.",
        "2. Figures to the right indicate full marks.",
        "3. Assume suitable data wherever necessary.",
        "Q1. Explain the binary search invariant on a sorted array. [CO2] [8]",
        "Q2. Answer the following:",
        "(a) Write a Python function to reverse a singly linked list. [6]",
        "(b) State the time complexity of your function. [2]",
        "Q3. Design a hash table for storing student records. [8]",
    ],
    [
        "OR",
        "Q3. Design a BST insertion algorithm for the same records. [8]",
        "Q4. Consider the following case study.",
        "A campus network stores router ids in a table.",
        "| Router | Degree |",
        "| R1 | 3 |",
        "| R2 | 2 |",
        "Trace BFS from R1 and list the visit order. [8]",
        "Q5. Implement merge sort and preserve stability. [8]",
        "Continue the implementation notes on the next page if needed.",
    ],
]

LABELLED_UNIVERSITY = [
    {"number": "1", "marks": 8, "token": "binary search invariant"},
    {"number": "2", "marks": None, "token": "Answer the following"},
    {"number": "2(a)", "marks": 6, "token": "reverse a singly linked list"},
    {"number": "2(b)", "marks": 2, "token": "time complexity"},
    {"number": "3", "marks": 8, "token": "hash table"},
    {"number": "3", "marks": 8, "token": "BST insertion"},
    {"number": "4", "marks": 8, "token": "Trace BFS"},
    {"number": "5", "marks": 8, "token": "merge sort"},
]


def write_university_pdf(path: Path) -> Path:
    return write_lines_pdf(path, UNIVERSITY_PAGES)


def write_numeric_pdf(path: Path) -> Path:
    return write_lines_pdf(
        path,
        [[
            "Course: Algorithms",
            "Maximum Marks: 20",
            "1) Define a stable sorting algorithm. [5]",
            "2) Compare quicksort and heapsort. [7]",
            "3) Write a function that returns the kth smallest element. [8]",
        ]],
    )


def write_roman_pdf(path: Path) -> Path:
    return write_lines_pdf(
        path,
        [[
            "Course: Discrete Mathematics",
            "I. Explain sets and relations. [5]",
            "II. Prove that a tree with n vertices has n-1 edges. [5]",
            "(i) State the induction hypothesis. [2]",
            "(ii) Complete the inductive step. [3]",
        ]],
    )


def write_code_table_pdf(path: Path) -> Path:
    return write_lines_pdf(
        path,
        [[
            "Q1. Implement the function below and explain each line. [10]",
            "```",
            "def binary_search(nums, target):",
            "    low, high = 0, len(nums) - 1",
            "    return -1",
            "```",
            "Q2. Use the table to answer the question. [5]",
            "| Operation | Complexity |",
            "| Search | O(log n) |",
            "| Insert | O(n) |",
        ]],
    )


def write_missing_marks_pdf(path: Path) -> Path:
    return write_lines_pdf(
        path,
        [[
            "Maximum Marks: 10",
            "Q1. Explain hashing.",
            "Q1. Explain hashing collisions. [10]",
        ]],
    )


def write_spanning_pdf(path: Path) -> Path:
    return write_lines_pdf(
        path,
        [
            [
                "Q1. Write a detailed note on graph traversal. [10]",
                "Include BFS and DFS with one worked example.",
            ],
            [
                "The example graph contains vertices A, B, C and D.",
                "Show the queue or stack state after each step.",
                "Q2. Define a bipartite graph. [5]",
            ],
        ],
    )


def write_docx_paper(path: Path) -> Path:
    document = Document()
    document.add_heading("Mid Semester Examination", level=1)
    document.add_paragraph("Course: Data Structures")
    document.add_paragraph("Maximum Marks: 15")
    document.add_paragraph("Q1. Explain stack overflow with one example. [5]")
    document.add_paragraph("Q2. Implement a queue using two stacks. [10]")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Operation"
    table.cell(0, 1).text = "Cost"
    table.cell(1, 0).text = "enqueue"
    table.cell(1, 1).text = "O(1)"
    document.save(str(path))
    return path


def write_ocr_paper(path: Path) -> Path:
    image = Image.new("RGB", (1275, 1650), "white")
    draw = ImageDraw.Draw(image)
    title = _font(42, bold=True)
    body = _font(32)
    lines = [
        "END SEMESTER EXAMINATION",
        "Q1. EXPLAIN BINARY SEARCH. [8]",
        "Q2. WRITE A FUNCTION TO REVERSE A LIST. [7]",
    ]
    y = 80
    for index, line in enumerate(lines):
        draw.text((70, y), line, fill="black", font=title if index == 0 else body)
        y += 80
    image_path = path.with_suffix(".png")
    image.save(image_path)
    c = canvas.Canvas(str(path), pagesize=letter)
    c.drawImage(ImageReader(str(image_path)), 0, 0, width=letter[0], height=letter[1])
    c.save()
    return path


def write_ambiguous_pdf(path: Path) -> Path:
    return write_lines_pdf(
        path,
        [[
            "Please solve the take-home problems discussed in class.",
            "Focus on correctness and complexity.",
        ]],
    )


def build_question_fixtures(root: Path) -> dict[str, Path]:
    root.mkdir(parents=True, exist_ok=True)
    return {
        "university_pdf": write_university_pdf(root / "university_ese.pdf"),
        "numeric_pdf": write_numeric_pdf(root / "numeric_paper.pdf"),
        "roman_pdf": write_roman_pdf(root / "roman_paper.pdf"),
        "code_table_pdf": write_code_table_pdf(root / "code_table_paper.pdf"),
        "missing_marks_pdf": write_missing_marks_pdf(root / "missing_marks.pdf"),
        "spanning_pdf": write_spanning_pdf(root / "spanning_paper.pdf"),
        "docx_paper": write_docx_paper(root / "mse_paper.docx"),
        "ocr_paper": write_ocr_paper(root / "ocr_paper.pdf"),
        "ambiguous_pdf": write_ambiguous_pdf(root / "ambiguous_paper.pdf"),
    }
