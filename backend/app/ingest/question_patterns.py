"""Owner: P3 - Numbering, instruction, OR, and section patterns for question papers."""

from __future__ import annotations

import re

ROMAN = r"(?:x|ix|viii|vii|vi|v|iv|iii|ii|i)"

MAIN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("q_prefix", re.compile(r"^(?:Q(?:uestion)?\.?\s*)(\d+)\s*(?:[\.\)\:\-]|$)(?:\s+(.*))?$", re.IGNORECASE)),
    ("numeric_dot", re.compile(r"^(\d+)\s*[\.\)]\s+(.*)$")),
    ("roman_main", re.compile(rf"^({ROMAN})\s*[\.\)]\s+(.*)$", re.IGNORECASE)),
)

NESTED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("numeric_sub", re.compile(r"^(?:Q(?:uestion)?\.?\s*)?(\d+)\s*\(\s*([a-z]|" + ROMAN + r")\s*\)\s*(.*)$", re.IGNORECASE)),
    ("roman_paren", re.compile(rf"^\(\s*({ROMAN})\s*\)\s*(.*)$", re.IGNORECASE)),
    ("letter_paren", re.compile(r"^\(\s*([a-z])\s*\)\s*(.*)$", re.IGNORECASE)),
    ("letter_dot", re.compile(r"^([a-h])\s*[\.\)]\s+(.*)$", re.IGNORECASE)),
)

OR_LINE = re.compile(r"^(?:or|or\s*:)$", re.IGNORECASE)
OR_INLINE = re.compile(r"\bor\b", re.IGNORECASE)
SECTION_RE = re.compile(
    r"^(?:section|part)\s*[-:]?\s*([A-Z0-9]+)\b(.*)$",
    re.IGNORECASE,
)
OPTIONAL_RE = re.compile(
    r"(?:attempt|answer|solve)\s+any\s+(\d+)(?:\s+out\s+of\s+(\d+))?",
    re.IGNORECASE,
)
INSTRUCTION_RE = re.compile(
    r"(instructions?|attempt all|attempt any|figures to the right|use of calculators?|"
    r"assume suitable|answer all|maximum marks|max(?:imum)?\s*marks|duration|"
    r"time\s*[:\-]|hours?|semester|examination|university|institute|roll\s*no)",
    re.IGNORECASE,
)
CASE_STUDY_RE = re.compile(r"^(case\s+study|read the following|consider the following)\b", re.IGNORECASE)
MAX_MARKS_RE = re.compile(r"(?:maximum|max\.?|total)\s*marks?\s*[:=\-]?\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
DURATION_RE = re.compile(r"(?:time|duration)\s*[:=\-]?\s*(\d+)\s*(hours?|hrs?|minutes?|mins?)", re.IGNORECASE)
CODE_FENCE = re.compile(r"^```")
CODE_LINE = re.compile(r"^(\s{4,}|\t+|def |class |return |for |while |if |elif |else:|import |from )")
LIST_PREFIX = re.compile(r"^[-*•]\s+")
HEADING_PREFIX = re.compile(r"^#+\s*")
INLINE_SPLIT = re.compile(
    r"(?="
    r"(?:(?<=\s)|^)"
    r"(?:"
    r"OR\b|"
    r"Q(?:uestion)?\.?\s*\d+\b|"
    r"\d{1,2}\s*[\.\)]\s+\S|"
    r"\(\s*[a-h]\s*\)|"
    r"\(\s*(?:viii|vii|iii|ii|iv|ix|vi|xi|i|v|x)\s*\)|"
    r"(?:VIII|VII|III|II|IV|IX|VI|XI|I|V|X)\s*[\.\)]\s+\S"
    r")"
    r")",
    re.IGNORECASE,
)


def normalize_line(line: str) -> str:
    text = HEADING_PREFIX.sub("", line or "").strip()
    text = LIST_PREFIX.sub("", text).strip()
    return text


_NUMERIC_MARKER = re.compile(r"\d{1,2}\s*[\.\)]\s+\S")
_OPERATOR_BOUNDARY = set("+-*/=<>")


def _numeric_split_allowed(text: str, start: int) -> bool:
    index = start - 1
    while index >= 0 and text[index].isspace():
        index -= 1
    if index < 0:
        return True
    return text[index] not in _OPERATOR_BOUNDARY


def split_embedded_markers(text: str) -> list[str]:
    cleaned = normalize_line(text)
    if not cleaned:
        return []
    cuts = [0]
    for match in INLINE_SPLIT.finditer(cleaned):
        start = match.start()
        if start <= 0:
            continue
        marker = cleaned[start:]
        if _NUMERIC_MARKER.match(marker) and not _numeric_split_allowed(cleaned, start):
            continue
        cuts.append(start)
    cuts.append(len(cleaned))
    parts = [cleaned[cuts[i] : cuts[i + 1]].strip() for i in range(len(cuts) - 1)]
    return [part for part in parts if part] or [cleaned]


def match_question_start(line: str) -> dict[str, str] | None:
    text = (line or "").strip()
    if not text:
        return None
    for style, pattern in NESTED_PATTERNS:
        match = pattern.match(text)
        if not match:
            continue
        if style == "numeric_sub":
            parent, child, rest = match.group(1), match.group(2), match.group(3) or ""
            return {
                "style": style,
                "level": "sub",
                "number": f"{parent}({child.lower()})",
                "parent_number": parent,
                "body": rest.strip(),
            }
        label, rest = match.group(1), match.group(2) or ""
        number = f"({label.lower()})" if style == "roman_paren" else label.lower()
        return {
            "style": style,
            "level": "nested" if style == "roman_paren" else "sub",
            "number": number,
            "parent_number": "",
            "body": rest.strip(),
        }
    for style, pattern in MAIN_PATTERNS:
        match = pattern.match(text)
        if not match:
            continue
        number, rest = match.group(1), (match.group(2) or "").strip()
        return {
            "style": style,
            "level": "main",
            "number": number.upper() if style == "roman_main" else number,
            "parent_number": "",
            "body": rest,
        }
    return None


def looks_like_instruction(line: str) -> bool:
    return bool(INSTRUCTION_RE.search(line or ""))
