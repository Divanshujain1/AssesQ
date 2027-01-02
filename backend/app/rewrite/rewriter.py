"""Owner: P3 - Build a grounded rewrite prompt and produce a validated LLM proposal."""

from __future__ import annotations

from app.rewrite.p2_bridge import complete_rewrite
from app.rewrite.rag_context import format_untrusted_context
from app.rewrite.schemas import Citation, RewriteLLMOutput, RewriteRequest, RewriteStrategy
from app.rewrite.strategies import select_strategy

QUESTION_OPEN = "<original_question_untrusted>"
QUESTION_CLOSE = "</original_question_untrusted>"


def build_prompt(
    request: RewriteRequest,
    citations: list[Citation],
    strategy: RewriteStrategy,
    report_summary: str,
) -> str:
    outcomes = ", ".join(request.outcomes) or "(none provided)"
    rubric = request.rubric or []
    return "\n".join(
        [
            "Rewrite the exam question into a reasoning-oriented proposal.",
            "Preserve marks, outcomes, type, and comparable time expectations.",
            "Do not include a solution or answer key.",
            "Cite only chunk_id values from the retrieved context.",
            f"Strategy: {strategy}",
            f"AI-use policy: {request.ai_policy}",
            f"Marks: {request.marks}",
            f"Time minutes: {request.time_minutes}",
            f"Type: {request.question_type}",
            f"Outcomes: {outcomes}",
            f"Rubric: {rubric}",
            f"OR group: {request.or_group}",
            f"Parent-child: parent={request.parent_id} children={request.children_ids}",
            f"P2 vulnerability context: {report_summary}",
            QUESTION_OPEN,
            request.original_text,
            QUESTION_CLOSE,
            format_untrusted_context(citations),
        ]
    )


def generate_rewrite(
    request: RewriteRequest,
    citations: list[Citation],
    report_summary: str,
) -> tuple[RewriteLLMOutput, RewriteStrategy, str, str, str]:
    strategy = select_strategy(
        request.question_type,
        request.ai_policy,
        None if request.vulnerability_report is None else request.vulnerability_report.vulnerability_band,
    )
    prompt = build_prompt(request, citations, strategy, report_summary)
    output, model, prompt_version, execution = complete_rewrite(
        prompt=prompt,
        schema=RewriteLLMOutput,
        request=request.model_dump(),
        citations=[citation.model_dump() for citation in citations],
        strategy=strategy,
    )
    # Strategy is selected deterministically; do not let the model silently switch type-incompatible modes.
    if output.strategy != strategy:
        output = output.model_copy(update={"strategy": strategy})
    return output, strategy, model, prompt_version, execution
