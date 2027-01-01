"""Owner: P3 - Optional structured LLM fallback through P2's llm.complete interface."""

from __future__ import annotations

from typing import Any, Callable

from app.ingest.question_schemas import ExtractionResult, QuestionRecord, validate_question_record

_COMPLETER: Callable[..., Any] | None = None

FORBIDDEN_FALLBACK_KINDS = {"answer_key", "hidden_tests", "grading_vault", "rubric_key"}


def set_llm_completer(completer: Callable[..., Any] | None) -> None:
    global _COMPLETER
    _COMPLETER = completer


def _load_p2_completer() -> Callable[..., Any] | None:
    if _COMPLETER is not None:
        return _COMPLETER
    try:
        from app.llm.client import complete
    except Exception:
        return None
    if not callable(complete):
        return None
    return complete


def needs_fallback(result: ExtractionResult) -> bool:
    if not result.questions:
        return True
    if any(question.review_flags for question in result.questions if "ambiguous_document" in question.review_flags):
        return True
    numbered = [question for question in result.questions if question.number]
    return len(numbered) == 0


def apply_llm_fallback(
    result: ExtractionResult,
    *,
    paper_text: str,
    doc_kind: str | None,
    source: str,
    doc_id: str,
) -> ExtractionResult:
    kind = str(doc_kind or "").strip().lower()
    if kind in FORBIDDEN_FALLBACK_KINDS:
        result.warnings.append(
            {
                "code": "llm_fallback_blocked",
                "message": "Answer keys and hidden tests are never sent to the LLM fallback.",
            }
        )
        return result
    if not needs_fallback(result):
        return result

    completer = _load_p2_completer()
    if completer is None:
        result.warnings.append(
            {
                "code": "llm_fallback_unavailable",
                "message": "P2 llm.complete is not available; deterministic extraction was kept for faculty review.",
            }
        )
        return result

    prompt = (
        "Extract exam questions as JSON. Use only the paper text. "
        "Do not invent marks, outcomes, or numbering.\n\n"
        f"{paper_text}"
    )
    try:
        raw = completer(prompt=prompt, paper_text=paper_text)
    except TypeError:
        try:
            raw = completer(prompt)
        except Exception as exc:
            result.warnings.append({"code": "llm_fallback_failed", "message": str(exc)})
            return result
    except Exception as exc:
        result.warnings.append({"code": "llm_fallback_failed", "message": str(exc)})
        return result

    payload = raw.get("questions") if isinstance(raw, dict) else getattr(raw, "questions", None)
    if not payload:
        result.warnings.append(
            {
                "code": "llm_fallback_empty",
                "message": "LLM fallback returned no questions; original extract was preserved.",
            }
        )
        return result

    rebuilt: list[QuestionRecord] = []
    for index, item in enumerate(payload, start=1):
        data = item if isinstance(item, dict) else dict(item)
        text = str(data.get("text") or "").strip()
        if not text:
            continue
        record = QuestionRecord(
            id=str(data.get("id") or f"q{index}"),
            text=text,
            marks=data.get("marks"),
            time_minutes=data.get("time_minutes"),
            outcomes=list(data.get("outcomes") or []),
            type=data.get("type"),
            rubric=list(data.get("rubric") or []),
            number=str(data.get("number") or ""),
            source=source,
            doc_id=doc_id,
            original_text=text,
            needs_review=True,
            review_flags=["llm_fallback"],
            extraction_method="llm_fallback",
        )
        validate_question_record(record.as_contract() | {"text": record.text})
        rebuilt.append(record)

    if not rebuilt:
        result.warnings.append(
            {
                "code": "llm_fallback_invalid",
                "message": "LLM fallback produced no schema-valid questions; original extract was preserved.",
            }
        )
        return result

    result.questions = rebuilt
    result.extraction_method = "llm_fallback"
    result.warnings.append(
        {
            "code": "llm_fallback_used",
            "message": "Deterministic parsing was ambiguous; structured LLM fallback was applied and flagged for review.",
        }
    )
    return result
