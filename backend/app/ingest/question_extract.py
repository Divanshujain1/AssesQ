"""Owner: P3 - Deterministic marks, CO, time, and question-type extraction."""

from __future__ import annotations

import re

_CO_RE = re.compile(r"\bCO\s*-?\s*(\d+)\b", re.IGNORECASE)
_TIME_RE = re.compile(r"\b(\d+)\s*(?:minutes?|mins?)\b", re.IGNORECASE)
_MARK_PATTERNS = (
    re.compile(r"\[(\d+(?:\.\d+)?)\s*(?:marks?|m)?\]", re.IGNORECASE),
    re.compile(r"\((\d+(?:\.\d+)?)\s*marks?\)", re.IGNORECASE),
    re.compile(r"\b(\d+(?:\.\d+)?)\s*marks?\b", re.IGNORECASE),
    re.compile(r"\bmarks?\s*[:=]\s*(\d+(?:\.\d+)?)\b", re.IGNORECASE),
)
_CODE_HINTS = re.compile(
    r"\b(implement|write\s+(?:a\s+)?(?:python\s+)?(?:program|function|code)|"
    r"write\s+(?:an?\s+)?sql(?:\s+query)?|sql\s+query|pseudocode|"
    r"source\s+code|leetcode|complexity of (?:your|the) (?:code|algorithm)|return the)\b",
    re.IGNORECASE,
)
_DESIGN_HINTS = re.compile(
    r"\b(design(?:\s+(?:a|an|the))?|architecture|uml|er\s+diagram|draw|flowchart|class\s+diagram)\b",
    re.IGNORECASE,
)
_SCHEMA_DESIGN = re.compile(r"\b(?:design|draw|propose)\b.{0,40}\bschema\b|\bschema\s+design\b", re.IGNORECASE)
_WRITTEN_HINTS = re.compile(
    r"\b(explain|describe|discuss|define|compare|prove|justify|what\s+is|why|derive|state|"
    r"trace|compute|calculate|debug|give\s+(?:one\s+|a\s+)?reason)\b",
    re.IGNORECASE,
)


def extract_outcomes(text: str) -> list[str]:
    found: list[str] = []
    for match in _CO_RE.finditer(text or ""):
        label = f"CO{int(match.group(1))}"
        if label not in found:
            found.append(label)
    return found


def extract_time_minutes(text: str) -> int | None:
    match = _TIME_RE.search(text or "")
    return int(match.group(1)) if match else None


def extract_marks(text: str) -> float | None:
    value: float | None = None
    source = text or ""
    first_line = source.splitlines()[0] if source else ""
    for candidate in (first_line, source):
        for pattern in _MARK_PATTERNS:
            matches = list(pattern.finditer(candidate))
            if matches:
                raw = matches[-1].group(1)
                value = float(raw)
                break
        if value is not None:
            break
    if value is None:
        return None
    return int(value) if value.is_integer() else value


def classify_question_type(text: str) -> str | None:
    body = text or ""
    code = bool(_CODE_HINTS.search(body) or "```" in body or re.search(r"^\s*(def |class |for |while |if )", body, re.MULTILINE))
    design = bool(_DESIGN_HINTS.search(body) or _SCHEMA_DESIGN.search(body))
    written = bool(_WRITTEN_HINTS.search(body))
    if code and not design:
        return "code"
    if design and not code and not written:
        return "design"
    if design and written and not code:
        # Prefer written when the item asks to explain or define a schema rather than produce one.
        if re.search(r"^\s*(explain|describe|discuss|define|compare|justify|state)\b", body, re.IGNORECASE):
            return "written"
        return "design"
    if code and design:
        return "code"
    if written:
        return "written"
    return None


def strip_metadata_tokens(text: str) -> str:
    cleaned = text or ""
    cleaned = _CO_RE.sub("", cleaned)
    for pattern in _MARK_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    cleaned = re.sub(r"\[\s*\]|\(\s*\)", "", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip(" \t-:")
