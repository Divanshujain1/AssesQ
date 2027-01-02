"""Owner: P2 - Public unified LLM client contract used by P2, P3, and P4.

PUBLIC CONTRACT (from docs/CONTRACTS.md & P3's backend/app/rewrite/p2_bridge.py):
    complete(
        model: str,
        prompt: str,
        schema: type[BaseModel],
        *,
        prompt_version: str = "v1",
        system: str | None = None,
        temperature: float = 0.0,
    ) -> LLMResult

COMPATIBILITY WITH P3:
  - P3's `rewrite/p2_bridge.py` calls `complete(model=..., prompt=..., schema=...,
    prompt_version=..., system=..., temperature=0.0)` and reads `.data`, `.model`,
    and `.prompt_version` on the returned object.
  - No provider SDK is imported at module load time, so imports are instant
    and LLM_MOCK=true works completely offline.
"""

from __future__ import annotations

import time
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from app.llm.cache import LLMCache, build_cache_key
from app.llm.config import LLMConfig, get_llm_config, infer_provider_family
from app.llm.mock_provider import MockAdapter
from app.llm.providers.anthropic_provider import AnthropicAdapter
from app.llm.providers.base import ProviderAdapter, RawProviderResponse
from app.llm.providers.gemini import GeminiAdapter
from app.llm.providers.openai_provider import OpenAIAdapter
from app.llm.structured import run_structured_with_retries
from app.llm.telemetry import (
    BudgetExceededError,
    CallMetric,
    TelemetryLedger,
    approx_token_count,
    get_telemetry,
)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMResult(BaseModel, Generic[SchemaT]):
    """Standardized return envelope for every LLM call across AssessIQ."""

    model_config = {"arbitrary_types_allowed": True}

    status: str  # "ok" | "failed"
    data: Any | None = None
    model: str
    provider: str
    prompt_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    cached: bool = False
    attempts: int = 1
    labelled_mock: bool = False
    error: str | None = None


class LLMClient:
    """Thread-safe multi-provider LLM client with caching, retries, & telemetry."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        *,
        cache: LLMCache | None = None,
        telemetry: TelemetryLedger | None = None,
        adapters: dict[str, ProviderAdapter] | None = None,
    ) -> None:
        self.config = config or get_llm_config()
        self.cache = cache or LLMCache(
            cache_dir=self.config.cache_dir,
            enabled=self.config.cache_enabled,
        )
        self.telemetry = telemetry or get_telemetry()
        self._mock_adapter = MockAdapter()
        self._adapters: dict[str, ProviderAdapter] = adapters or {
            "gemini": GeminiAdapter(self.config.gemini_api_key),
            "openai": OpenAIAdapter(self.config.openai_api_key),
            "anthropic": AnthropicAdapter(self.config.anthropic_api_key),
        }

    def _select_adapter(self, model: str) -> tuple[str, Any, bool]:
        """Return (provider_family, adapter_instance, is_mock)."""
        family = infer_provider_family(model)
        if self.config.mock_mode or family == "mock":
            return "mock", self._mock_adapter, True
        adapter = self._adapters.get(family)
        if adapter is None:
            raise ValueError(
                f"No provider adapter registered for model '{model}' (family='{family}')."
            )
        return family, adapter, False

    def health_summary(self) -> dict[str, Any]:
        """Return safe operational status (booleans only — NEVER returns API keys)."""
        return {
            "mock_mode": self.config.mock_mode,
            "solver_models": list(self.config.solver_models),
            "solver_families": sorted({infer_provider_family(m) for m in self.config.solver_models}),
            "grader_model": self.config.grader_model,
            "marker_model": self.config.marker_model,
            "checker_model": self.config.checker_model,
            "configured_keys": {
                "gemini": bool(self.config.gemini_api_key),
                "openai": bool(self.config.openai_api_key),
                "anthropic": bool(self.config.anthropic_api_key),
            },
            "cache_enabled": self.cache.enabled,
            "max_budget_usd": self.config.max_budget_usd,
            "telemetry": self.telemetry.summary(),
        }

    def complete(
        self,
        model: str,
        prompt: str,
        schema: type[SchemaT],
        *,
        prompt_version: str = "v1",
        system: str | None = None,
        temperature: float = 0.0,
    ) -> LLMResult[SchemaT]:
        """Execute a structured LLM call, returning validated Pydantic data or failed status."""
        effective_model = (model or self.config.default_model).strip()
        schema_name = schema.__name__
        t0 = time.perf_counter()

        # STEP 1: Pick which AI company (or offline Mock) will answer this call.
        # `family` is "gemini" | "openai" | "anthropic" | "mock".
        try:
            family, adapter, is_mock = self._select_adapter(effective_model)
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            err = f"adapter_error: {exc}"
            self.telemetry.record(
                CallMetric(
                    model=effective_model,
                    provider="unknown",
                    prompt_version=prompt_version,
                    schema_name=schema_name,
                    status="failed",
                    input_tokens=approx_token_count(prompt),
                    output_tokens=0,
                    latency_ms=latency_ms,
                    cost_usd=0.0,
                    cached=False,
                    error=err,
                )
            )
            return LLMResult(
                status="failed",
                data=None,
                model=effective_model,
                provider="unknown",
                prompt_version=prompt_version,
                latency_ms=latency_ms,
                error=err,
            )

        # STEP 2: Build a unique SHA-256 fingerprint of ALL inputs that affect the answer.
        # If the exact same call ran before, we return the saved result at $0.00 cost.
        # Changing the prompt version or temperature creates a new key -> fresh API call.
        cache_key = build_cache_key(
            model=effective_model,
            prompt_version=prompt_version,
            system=system,
            prompt=prompt,
            schema_name=schema_name,
            temperature=temperature,
            extra="mock" if is_mock else "live",
        )
        cached_entry = self.cache.get(cache_key)
        if cached_entry is not None:
            try:
                validated = schema.model_validate(cached_entry["data"])
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                self.telemetry.record(
                    CallMetric(
                        model=effective_model,
                        provider=family,
                        prompt_version=prompt_version,
                        schema_name=schema_name,
                        status="ok",
                        input_tokens=int(cached_entry.get("input_tokens", 0)),
                        output_tokens=int(cached_entry.get("output_tokens", 0)),
                        latency_ms=latency_ms,
                        cost_usd=0.0,
                        cached=True,
                    )
                )
                return LLMResult(
                    status="ok",
                    data=validated,
                    model=effective_model,
                    provider=family,
                    prompt_version=prompt_version,
                    input_tokens=int(cached_entry.get("input_tokens", 0)),
                    output_tokens=int(cached_entry.get("output_tokens", 0)),
                    latency_ms=latency_ms,
                    cost_usd=0.0,
                    cached=True,
                    attempts=1,
                    labelled_mock=is_mock,
                )
            except Exception:
                # Stale/incompatible cache entry: fall through and refresh.
                pass

        # STEP 3: Budget circuit breaker (live calls only).
        # Stops accidental runaway API bills BEFORE sending a paid request.
        if not is_mock:
            try:
                self.telemetry.check_budget(self.config.max_budget_usd)
            except BudgetExceededError as exc:
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                err = f"budget_exceeded: {exc}"
                self.telemetry.record(
                    CallMetric(
                        model=effective_model,
                        provider=family,
                        prompt_version=prompt_version,
                        schema_name=schema_name,
                        status="failed",
                        input_tokens=0,
                        output_tokens=0,
                        latency_ms=latency_ms,
                        cost_usd=0.0,
                        cached=False,
                        error=err,
                    )
                )
                return LLMResult(
                    status="failed",
                    data=None,
                    model=effective_model,
                    provider=family,
                    prompt_version=prompt_version,
                    latency_ms=latency_ms,
                    error=err,
                )

        def _invoke() -> RawProviderResponse:
            if is_mock:
                return adapter.generate(
                    model=effective_model,
                    prompt=prompt,
                    system=system,
                    temperature=temperature,
                    max_output_tokens=self.config.max_output_tokens,
                    timeout_seconds=self.config.timeout_seconds,
                    schema_name=schema_name,
                    schema=schema,
                )
            return adapter.generate(
                model=effective_model,
                prompt=prompt,
                system=system,
                temperature=temperature,
                max_output_tokens=self.config.max_output_tokens,
                timeout_seconds=self.config.timeout_seconds,
            )

        # STEP 4: Call the model with a hard wall-clock timeout + bounded retries.
        # Every retry re-checks JSON parsing and Pydantic schema validation.
        validated, raw, err, attempts = run_structured_with_retries(
            call_fn=_invoke,
            schema=schema,
            max_retries=self.config.max_retries,
            timeout_seconds=self.config.timeout_seconds,
            backoff_base_seconds=0.0 if is_mock else 0.25,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        in_tok = raw.input_tokens if raw else approx_token_count(prompt)
        out_tok = raw.output_tokens if raw else 0
        cost = 0.0 if is_mock else self.config.estimate_cost_usd(effective_model, in_tok, out_tok)

        # STEP 5: If all retries failed, NEVER invent a 0 score or fake answer.
        # Log the exact error to telemetry and return status="failed" loudly.
        if validated is None:
            self.telemetry.record(
                CallMetric(
                    model=effective_model,
                    provider=family,
                    prompt_version=prompt_version,
                    schema_name=schema_name,
                    status="failed",
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    latency_ms=latency_ms,
                    cost_usd=cost,
                    cached=False,
                    error=err,
                )
            )
            return LLMResult(
                status="failed",
                data=None,
                model=effective_model,
                provider=family,
                prompt_version=prompt_version,
                input_tokens=in_tok,
                output_tokens=out_tok,
                latency_ms=latency_ms,
                cost_usd=cost,
                cached=False,
                attempts=attempts,
                labelled_mock=is_mock,
                error=err,
            )

        # STEP 6: Only VALID responses get saved to cache (so outages retry cleanly later).
        self.cache.set(
            cache_key,
            {
                "data": validated.model_dump(mode="json"),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
            },
        )
        self.telemetry.record(
            CallMetric(
                model=effective_model,
                provider=family,
                prompt_version=prompt_version,
                schema_name=schema_name,
                status="ok",
                input_tokens=in_tok,
                output_tokens=out_tok,
                latency_ms=latency_ms,
                cost_usd=cost,
                cached=False,
            )
        )
        return LLMResult(
            status="ok",
            data=validated,
            model=effective_model,
            provider=family,
            prompt_version=prompt_version,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
            cost_usd=cost,
            cached=False,
            attempts=attempts,
            labelled_mock=is_mock,
        )


_DEFAULT_CLIENT: LLMClient | None = None


def get_default_client() -> LLMClient:
    """Return lazily constructed process-wide LLMClient."""
    global _DEFAULT_CLIENT
    if _DEFAULT_CLIENT is None:
        _DEFAULT_CLIENT = LLMClient()
    return _DEFAULT_CLIENT


def reset_default_client() -> None:
    """Reset singleton client (used in tests after changing env vars)."""
    global _DEFAULT_CLIENT
    _DEFAULT_CLIENT = None


def complete(
    model: str,
    prompt: str,
    schema: type[SchemaT],
    *,
    prompt_version: str = "v1",
    system: str | None = None,
    temperature: float = 0.0,
) -> LLMResult[SchemaT]:
    """Module-level public contract consumed by P2, P3 (`p2_bridge.py`), and P4."""
    return get_default_client().complete(
        model=model,
        prompt=prompt,
        schema=schema,
        prompt_version=prompt_version,
        system=system,
        temperature=temperature,
    )
