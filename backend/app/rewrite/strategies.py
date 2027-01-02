"""Owner: P3 - Choose rewrite strategies from question type and AI-use policy."""

from __future__ import annotations

from app.rewrite.schemas import AiPolicy, QuestionType, RewriteStrategy

TYPE_STRATEGIES: dict[QuestionType, tuple[RewriteStrategy, ...]] = {
    "written": ("explanation", "comparative", "scenario", "application"),
    "code": ("debugging", "code_modification", "constraint", "application"),
    "design": ("scenario", "comparative", "constraint", "application"),
}

POLICY_PREFERENCE: dict[AiPolicy, tuple[RewriteStrategy, ...]] = {
    "prohibit": ("explanation", "debugging", "comparative", "constraint"),
    "assisted": ("scenario", "application", "debugging", "comparative"),
    "native": ("application", "scenario", "code_modification", "constraint"),
}


def select_strategy(
    question_type: QuestionType,
    ai_policy: AiPolicy,
    vulnerability_band: str | None = None,
) -> RewriteStrategy:
    allowed = TYPE_STRATEGIES[question_type]
    preferred = POLICY_PREFERENCE.get(ai_policy, POLICY_PREFERENCE["prohibit"])
    if (vulnerability_band or "").lower() == "high":
        for strategy in ("debugging", "explanation", "constraint", "scenario"):
            if strategy in allowed:
                return strategy  # type: ignore[return-value]
    for strategy in preferred:
        if strategy in allowed:
            return strategy  # type: ignore[return-value]
    return allowed[0]
