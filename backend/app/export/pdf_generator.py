"""Render a safe assignment export without grading material."""

from __future__ import annotations

import html
from typing import Any


def render_assignment_html(assignment: dict[str, Any], questions: list[dict[str, Any]]) -> str:
    rows = "".join(f"<li><strong>{html.escape(str(q.get('text', '')))}</strong> &mdash; {q.get('marks', 0)} marks, {q.get('time_minutes', 20)} minutes</li>" for q in questions)
    return f"<html><body><h1>{html.escape(str(assignment.get('title', 'Assignment')))}</h1><p>AI policy: {html.escape(str(assignment.get('ai_policy', '')))} | Rubric version: {assignment.get('rubric_version', 1)}</p><ol>{rows}</ol></body></html>"


def generate_pdf(assignment: dict[str, Any], questions: list[dict[str, Any]]) -> bytes:
    rendered = render_assignment_html(assignment, questions)
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        from io import BytesIO
        stream = BytesIO(); pdf = canvas.Canvas(stream, pagesize=letter)
        y = 760
        for line in (assignment.get("title", "Assignment"), f"AI policy: {assignment.get('ai_policy', '')}", f"Rubric version: {assignment.get('rubric_version', 1)}", *[f"{q.get('text', '')} ({q.get('marks', 0)} marks)" for q in questions]):
            pdf.drawString(45, y, str(line)[:110]); y -= 22
            if y < 50: pdf.showPage(); y = 760
        pdf.save(); return stream.getvalue()
    except ImportError:
        # A valid minimal PDF keeps local demos offline when reportlab is absent.
        text = rendered.replace("<", "[").replace(">", "]")[:4000]
        escaped_text = text.replace("\\", "\\\\").replace(")", "\\)").replace("(", "\\(")
        body = f"BT /F1 10 Tf 40 760 Td ({escaped_text}) Tj ET".encode()
        objects = [b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj", b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj", b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj", f"4 0 obj<</Length {len(body)}>>stream\n".encode()+body+b"\nendstream endobj", b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj"]
        pdf = b"%PDF-1.4\n"; offsets = []
        for obj in objects: offsets.append(len(pdf)); pdf += obj + b"\n"
        xref = len(pdf); pdf += f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode()+b"".join(f"{x:010d} 00000 n \n".encode() for x in offsets)
        return pdf + f"trailer<</Size {len(objects)+1}/Root 1 0 R>>\nstartxref\n{xref}\n%%EOF".encode()
