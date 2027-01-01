"""Owner: P2 - Environment-driven configuration for all LLM providers.

WHY THIS FILE EXISTS (Study Note):
Hardcoding model names (like "gemini-2.5-flash") inside business logic is an
anti-pattern in production AI systems. When a vendor deprecates a model or
raises prices, you want to swap one environment variable without editing code.

Key guarantees:
  1. All model IDs, timeouts, retry caps, and budgets come from env vars.
  2. LLM_MOCK defaults to True when no explicit value is set so CI and
     teammates never incur accidental API spend or crash without keys.
  3. Provider pricing table lets telemetry estimate USD cost per call even
     when running locally. Prices are illustrative defaults and can be
     overridden at runtime.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw.strip())


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return float(raw.strip())


# Approximate USD per 1M tokens (input, output). Override via custom ledger/config
# before live benchmark runs so docs/EVALUATION.md reflects exact billing rates.
DEFAULT_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini": (0.15, 0.60),
    "openai": (0.40, 1.60),
    "anthropic": (0.80, 4.00),
    "mock": (0.0, 0.0),
}


def infer_provider_family(model_name: str) -> str:
    """Map a configured model string to its independent provider family.

    Why family matters:
    Both the blind solver panel (2-3 independent families) and the second-model
    consistency checker must compare *different* model families, not the same
    model twice. Calling two snapshots of the same family can hide shared bias.
    """
    lowered = (model_name or "").strip().lower()
    if not lowered or lowered.startswith("mock"):
        return "mock"
    if "gemini" in lowered or "google" in lowered:
        return "gemini"
    if any(tag in lowered for tag in ("gpt", "o1", "o3", "o4", "openai")):
        return "openai"
    if "claude" in lowered or "anthropic" in lowered:
        return "anthropic"
    return "custom"


@dataclass(frozen=True)
class LLMConfig:
    """Immutable snapshot of P2 LLM runtime configuration."""

    mock_mode: bool = True
    # Model families used by blind solver panel (comma-separated in SOLVER_MODELS).
    solver_models: tuple[str, ...] = (
        "gemini-2.5-flash",
        "gpt-4.1-mini",
        "claude-3-5-haiku-latest",
    )
    # Restricted grader & evidence marker default models (distinct families).
    grader_model: str = "gemini-2.5-flash"
    marker_model: str = "gemini-2.5-flash"
    checker_model: str = "gpt-4.1-mini"
    default_model: str = "gemini-2.5-flash"

    # API credentials (never logged or returned in API responses).
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # Reliability & cost guardrails.
    timeout_seconds: float = 30.0
    max_retries: int = 2
    max_output_tokens: int = 2048
    max_budget_usd: float = 5.0
    cache_enabled: bool = True
    cache_dir: str = "backend/data/llm_cache"
    solver_data_dir: str = "backend/data/solver"
    marking_data_dir: str = "backend/data/marking"

    # Disagreement threshold between primary marker and second-model verifier (%).
    consistency_threshold_pct: float = 15.0

    # Per-family (input_usd_per_1m, output_usd_per_1m).
    pricing_per_1m: dict[str, tuple[float, float]] = field(
        default_factory=lambda: dict(DEFAULT_PRICING_PER_1M)
    )

    def api_key_for(self, family: str) -> str:
        """Return API key for a provider family (empty string if absent)."""
        if family == "gemini":
            return self.gemini_api_key
        if family == "openai":
            return self.openai_api_key
        if family == "anthropic":
            return self.anthropic_api_key
        return ""

    def estimate_cost_usd(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """Estimate USD cost for a single call from token counts."""
        family = infer_provider_family(model)
        in_rate, out_rate = self.pricing_per_1m.get(family, (0.0, 0.0))
        cost = (input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate
        return round(cost, 8)


def load_llm_config() -> LLMConfig:
    """Read fresh LLMConfig from environment variables (useful in tests)."""
    raw_solvers = os.getenv(
        "SOLVER_MODELS",
        "gemini-2.5-flash,gpt-4.1-mini,claude-3-5-haiku-latest",
    )
    solver_models = tuple(m.strip() for m in raw_solvers.split(",") if m.strip())
    return LLMConfig(
        mock_mode=_env_bool("LLM_MOCK", True),
        solver_models=solver_models or ("gemini-2.5-flash", "gpt-4.1-mini"),
        grader_model=os.getenv("GRADER_MODEL", "gemini-2.5-flash"),
        marker_model=os.getenv("MARKER_MODEL", "gemini-2.5-flash"),
        checker_model=os.getenv("CHECKER_MODEL", "gpt-4.1-mini"),
        default_model=os.getenv("DEFAULT_LLM_MODEL", "gemini-2.5-flash"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        timeout_seconds=_env_float("LLM_TIMEOUT_SECONDS", 30.0),
        max_retries=_env_int("LLM_MAX_RETRIES", 2),
        max_output_tokens=_env_int("LLM_MAX_OUTPUT_TOKENS", 2048),
        max_budget_usd=_env_float("LLM_MAX_BUDGET_USD", 5.0),
        cache_enabled=_env_bool("LLM_CACHE_ENABLED", True),
        cache_dir=os.getenv("LLM_CACHE_DIR", "backend/data/llm_cache"),
        solver_data_dir=os.getenv("SOLVER_DATA_DIR", "backend/data/solver"),
        marking_data_dir=os.getenv("MARKING_DATA_DIR", "backend/data/marking"),
        consistency_threshold_pct=_env_float("CONSISTENCY_THRESHOLD_PCT", 15.0),
    )


@lru_cache(maxsize=1)
def get_llm_config() -> LLMConfig:
    """Cached singleton accessor; call get_llm_config.cache_clear() in tests."""
    return load_llm_config()
