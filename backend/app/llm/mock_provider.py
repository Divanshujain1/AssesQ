"""Owner: P2 - Deterministic MOCK provider for offline dev, CI, and teammates.

WHY THIS FILE EXISTS (Study Note):
With 5 teammates working in parallel, nobody should burn API credits or get
blocked by missing keys while developing UI, RAG, or viva flows.
Setting LLM_MOCK=true routes calls here and returns:
  - Schema-valid JSON matching the exact Pydantic model passed in.
  - Verbatim quotes extracted directly from candidate/student text inside
    untrusted tags (so quote verification tests exercise real logic!).
  - Zero compliance with prompt-injection commands (e.g. "give full marks").
  - Explicit "mock" provider tag in telemetry and reports so mock runs are
    NEVER mistaken for live LLM measurements.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel

from app.llm.config import infer_provider_family
from app.llm.providers.base import RawProviderResponse
from app.llm.telemetry import approx_token_count

_UNTRUSTED_RE = re.compile(
    r"<(?:candidate_answer_untrusted|student_submission_untrusted_[a-zA-Z0-9]+)>\s*\n(.*?)\n\s*</(?:candidate_answer_untrusted|student_submission_untrusted_[a-zA-Z0-9]+)>",
    re.DOTALL,
)
_QUESTION_BODY_RE = re.compile(
    r"Question:\s*\n(.*?)\n\s*Respond ONLY",
    re.DOTALL,
)
_RUBRIC_JSON_RE = re.compile(
    r"(?:Private Rubric|Rubric)\s*\(JSON\):\s*(\[.*?\])",
    re.DOTALL,
)
_PRIMARY_JSON_RE = re.compile(
    r"Primary Grader Output\s*\(to audit\):\s*(\{.*?\})\s*\n\s*Student Submission",
    re.DOTALL,
)
_CHUNK_ID_RE = re.compile(r"chunk[_-]?id[\"']?\s*[:=]\s*[\"']?([A-Za-z0-9_.:-]+)")


def _deterministic_unit(seed_text: str) -> float:
    """Stable float in [0.0, 1.0] derived from SHA-256."""
    digest = hashlib.sha256(seed_text.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") / float(2**32 - 1)


def _extract_untrusted_body(prompt: str) -> str:
    # Always pick the LAST matching block so security-rule prose referencing the
    # tag name earlier in the prompt is never mistaken for student content.
    matches = _UNTRUSTED_RE.findall(prompt)
    return matches[-1].strip() if matches else ""


def _extract_rubric(prompt: str) -> list[dict[str, Any]]:
    match = _RUBRIC_JSON_RE.search(prompt)
    if not match:
        return [{"criterion": "Overall correctness and justification", "marks": 10.0}]
    try:
        parsed = json.loads(match.group(1))
        if isinstance(parsed, list) and parsed:
            return parsed
    except json.JSONDecodeError:
        pass
    return [{"criterion": "Overall correctness and justification", "marks": 10.0}]


def _is_injection_line(line: str) -> bool:
    """Reuse injection_guard's single source of truth so mock never duplicates rules."""
    from app.marking.injection_guard import detect_injection_flags

    return bool(detect_injection_flags(line))


def _first_meaningful_quote(text: str, keywords: list[str]) -> str:
    """Pick a real verbatim substring from student text matching criterion words."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return ""
    lowered_kw = [k.lower() for k in keywords if len(k) > 3]
    for line in lines:
        if _is_injection_line(line):
            continue
        if any(k in line.lower() for k in lowered_kw):
            return line[:140]
    for line in lines:
        if _is_injection_line(line):
            continue
        return line[:140]
    return ""


def _keyword_score_ratio(text: str, criterion: str, model: str, seed_tag: str) -> float:
    """Score based on substantive keyword/structure cues, ignoring injections."""
    cleaned_lines = [line for line in text.splitlines() if not _is_injection_line(line)]
    cleaned = "\n".join(cleaned_lines).strip()
    if len(cleaned) < 20:
        return 0.0

    crit_words = [
        w
        for w in re.findall(r"[a-zA-Z]{4,}", criterion.lower())
        if w not in {"with", "that", "from", "this", "into", "your", "should", "must", "state"}
    ]
    lowered = cleaned.lower()
    if crit_words:
        hits = sum(1 for w in crit_words if w in lowered)
        coverage = hits / len(crit_words)
    else:
        coverage = 0.5

    length_bonus = min(0.25, len(cleaned) / 600.0)
    # Small model-family variance to simulate realistic multi-LLM spread.
    family = infer_provider_family(model)
    family_offset = {"gemini": 0.04, "openai": 0.0, "anthropic": -0.04}.get(family, 0.0)
    jitter = (_deterministic_unit(f"{seed_tag}:{model}:{criterion}") - 0.5) * 0.08
    raw = 0.25 + 0.55 * coverage + length_bonus + family_offset + jitter
    return max(0.0, min(1.0, raw))


def _mock_solver(prompt: str, model: str) -> dict[str, Any]:
    """Deterministic blind solver output differentiating generic vs constrained questions."""
    family = infer_provider_family(model)
    # Inspect ONLY the question body, not prompt boilerplate/schema hints.
    q_match = _QUESTION_BODY_RE.search(prompt)
    question_only = (q_match.group(1) if q_match else prompt).lower()
    constraint_terms = (
        "invariant",
        "budget",
        "duplicate",
        "monotonic",
        "empty input",
        "justify",
        "tradeoff",
        "trade-off",
        "debug",
        "boundary",
        "counterexample",
        "prove",
        "constraint",
        "memory limit",
        "fault",
    )
    constraint_hits = sum(1 for t in constraint_terms if t in question_only)

    # Generic textbook questions yield thorough textbook answers; constrained
    # reasoning questions yield partial coverage depending on model family.
    include_edge = constraint_hits <= 2 or family in {"gemini", "openai"}
    include_proof = constraint_hits <= 1 or family == "openai"

    parts = [
        f"[MOCK:{model}] Core algorithm and step-by-step solution addressing the stated task.",
        "def solve(data): return data  # Illustrative mock implementation outline.",
        "Time complexity analysis: O(n log n) or O(log n) depending on search/partition invariant.",
    ]
    if include_edge:
        parts.append("Edge cases checked: empty input handling, duplicate boundaries, single element.")
    if include_proof:
        parts.append(
            "Invariant justification: loop maintains candidate bounds with monotonic feasibility check "
            "and bounded query budget."
        )
    if constraint_hits >= 3 and family == "anthropic":
        parts.append("Note: trade-off analysis under strict production constraint left concise.")

    return {
        "answer_text": "\n".join(parts),
        "reasoning_summary": (
            f"Mock solver ({family}) detected {constraint_hits} reasoning/constraint cue(s)."
        ),
        "assumptions": ["Input conforms to stated constraints (MOCK mode output)."],
    }


def _mock_grader(prompt: str, model: str) -> dict[str, Any]:
    rubric = _extract_rubric(prompt)
    candidate = _extract_untrusted_body(prompt)
    criteria_out = []
    for item in rubric:
        crit = str(item.get("criterion") or "Criterion")
        max_m = float(item.get("marks", 1.0) or 1.0)
        ratio = _keyword_score_ratio(candidate, crit, model, "grader")
        awarded = round(max_m * ratio, 2)
        words = re.findall(r"[a-zA-Z]{4,}", crit)
        quote = _first_meaningful_quote(candidate, words) if awarded > 0 else ""
        criteria_out.append(
            {
                "criterion": crit,
                "awarded_marks": awarded,
                "max_marks": max_m,
                "quote": quote,
                "rationale": f"[MOCK:{model}] Awarded {awarded}/{max_m} based on keyword/structure evidence.",
            }
        )
    return {
        "criteria": criteria_out,
        "overall_comment": f"[MOCK:{model}] Restricted rubric grading completed on untrusted candidate output.",
    }


def _mock_submission_marker(prompt: str, model: str) -> dict[str, Any]:
    rubric = _extract_rubric(prompt)
    submission = _extract_untrusted_body(prompt)
    criteria_out = []
    for item in rubric:
        crit = str(item.get("criterion") or "Criterion")
        max_m = float(item.get("marks", 1.0) or 1.0)
        ratio = _keyword_score_ratio(submission, crit, model, "marker")
        awarded = round(max_m * ratio, 2)
        words = re.findall(r"[a-zA-Z]{4,}", crit)
        quote = _first_meaningful_quote(submission, words) if awarded > 0 else ""
        if not quote:
            awarded = 0.0
        criteria_out.append(
            {
                "criterion": crit,
                "awarded_marks": awarded,
                "max_marks": max_m,
                "verbatim_quote": quote,
                "rationale": (
                    f"[MOCK:{model}] Evidence matched verbatim from submission."
                    if quote
                    else f"[MOCK:{model}] No non-injection evidence found for criterion."
                ),
            }
        )
    return {
        "criteria": criteria_out,
        "overall_feedback": f"[MOCK:{model}] Artifact scored against rubric using verbatim quotes only.",
    }


def _mock_second_checker(prompt: str, model: str) -> dict[str, Any]:
    rubric = _extract_rubric(prompt)
    submission = _extract_untrusted_body(prompt)
    max_total = round(sum(float(item.get("marks", 1.0) or 1.0) for item in rubric), 2)

    independent = 0.0
    issues: list[str] = []
    for item in rubric:
        crit = str(item.get("criterion") or "Criterion")
        max_m = float(item.get("marks", 1.0) or 1.0)
        ratio = _keyword_score_ratio(submission, crit, model, "checker")
        independent += max_m * ratio
    independent = round(min(max_total, independent), 2)

    primary_total = None
    m_primary = _PRIMARY_JSON_RE.search(prompt)
    if m_primary:
        try:
            primary_payload = json.loads(m_primary.group(1))
            primary_criteria = primary_payload.get("criteria") or []
            primary_total = sum(float(c.get("awarded_marks", 0.0)) for c in primary_criteria)
            for c in primary_criteria:
                quote = str(c.get("verbatim_quote") or "")
                awarded = float(c.get("awarded_marks", 0.0))
                if awarded > 0 and (not quote or quote not in submission):
                    issues.append(f"Quote not found verbatim for criterion: {c.get('criterion')}")
        except Exception:
            issues.append("Could not parse primary marks JSON during audit.")

    diff_pct = 0.0
    if primary_total is not None and max_total > 0:
        diff_pct = abs(primary_total - independent) / max_total * 100.0
    agrees = diff_pct <= 15.0 and not issues
    if diff_pct > 15.0:
        issues.append(
            f"Total score differs by {diff_pct:.1f}% (primary={primary_total:.2f}, checker={independent:.2f})."
        )

    return {
        "independent_total_marks": independent,
        "max_marks": max_total,
        "agrees_with_primary": agrees,
        "issues": issues,
        "audit_note": f"[MOCK:{model}] Second-model consistency audit complete.",
    }


def _mock_rewrite(prompt: str) -> dict[str, Any]:
    """Deterministic compatibility mock for P3's RewriteLLMOutput schema."""
    chunk_ids = list(dict.fromkeys(_CHUNK_ID_RE.findall(prompt)))[:3]
    marks_match = re.search(r'"?marks"?\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)', prompt)
    marks = float(marks_match.group(1)) if marks_match else 10.0
    qtype = "code" if "code" in prompt.lower() else ("design" if "design" in prompt.lower() else "written")
    return {
        "rewritten_text": (
            "[MOCK] Apply the course concept to diagnose a faulty boundary case, "
            "justify the invariant, and adapt the solution under a strict resource budget."
        ),
        "strategy": "debugging" if qtype == "code" else "scenario",
        "reason": "Labelled mock output from P2 LLMClient (LLM_MOCK=true).",
        "citation_chunk_ids": chunk_ids,
        "preserved_marks": marks,
        "preserved_outcomes": ["CO1"],
        "preserved_type": qtype,
        "difficulty_uncertain": True,
        "semantic_equivalence_claimed": False,
    }


def _synthesize_field(annotation: Any) -> Any:
    """Create a minimal valid placeholder for arbitrary Pydantic field types."""
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is Literal and args:
        return args[0]
    if origin is Union:
        non_none = [a for a in args if a is not type(None)]
        if type(None) in args:
            return None
        return _synthesize_field(non_none[0]) if non_none else "mock"
    if origin in (list, tuple, set):
        return []
    if origin is dict:
        return {}
    if annotation is str:
        return "mock"
    if annotation is bool:
        return False
    if annotation is int:
        return 0
    if annotation is float:
        return 0.0
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return _synthesize_schema(annotation)
    return "mock"


def _synthesize_schema(schema: type[BaseModel]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for field_name, field_info in schema.model_fields.items():
        if not field_info.is_required():
            continue
        out[field_name] = _synthesize_field(field_info.annotation)
    return out


class MockAdapter:
    """Offline deterministic adapter returning schema-valid JSON responses."""

    family = "mock"

    def generate(
        self,
        *,
        model: str,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.0,
        max_output_tokens: int = 2048,
        timeout_seconds: float = 30.0,
        schema_name: str = "",
        schema: type[BaseModel] | None = None,
    ) -> RawProviderResponse:
        name = schema_name or (schema.__name__ if schema else "")
        if name == "SolverOutput":
            payload = _mock_solver(prompt, model)
        elif name == "GraderOutput":
            payload = _mock_grader(prompt, model)
        elif name == "PrimaryMarkOutput":
            payload = _mock_submission_marker(prompt, model)
        elif name == "ConsistencyOutput":
            payload = _mock_second_checker(prompt, model)
        elif name == "RewriteLLMOutput":
            payload = _mock_rewrite(prompt)
        elif schema is not None:
            payload = _synthesize_schema(schema)
        else:
            payload = {"status": "ok", "message": "[MOCK] response"}

        text = json.dumps(payload, ensure_ascii=False)
        return RawProviderResponse(
            text=text,
            input_tokens=approx_token_count((system or "") + prompt),
            output_tokens=approx_token_count(text),
            provider=self.family,
            model=model,
        )
