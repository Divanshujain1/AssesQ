"""Owner: P2 - Token, latency, cost, and reliability telemetry for every LLM call.

WHY THIS FILE EXISTS (Study Note):
In production LLM platforms, you cannot improve cost, speed, or reliability
unless you measure every call. This ledger tracks:
  - Total tokens (input + output)
  - Estimated USD spend vs hard budget cap (prevents runaway hackathon bills!)
  - Cache hit rate (shows how much money caching saved)
  - Median and p95 latency (required for docs/EVALUATION.md)
  - Failure count and error codes (never hidden or silenced)
"""

from __future__ import annotations

import logging
import math
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any

logger = logging.getLogger("assessiq.llm.telemetry")


def approx_token_count(text: str) -> int:
    """Estimate token count when a provider doesn't return usage metadata.

    Uses tiktoken (cl100k_base) if available; otherwise falls back to a safe
    ~4 chars/token heuristic so telemetry never crashes offline.
    """
    if not text:
        return 0
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return max(1, math.ceil(len(text) / 4))


@dataclass(frozen=True)
class CallMetric:
    """Immutable telemetry record for one LLM invocation."""

    model: str
    provider: str
    prompt_version: str
    schema_name: str
    status: str  # "ok" | "failed"
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float
    cached: bool
    timestamp: float = field(default_factory=time.time)
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class BudgetExceededError(RuntimeError):
    """Raised before making a live API call if session spend hits max_budget_usd."""


class TelemetryLedger:
    """Thread-safe in-memory ledger of LLM call metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[CallMetric] = []

    def record(self, metric: CallMetric) -> None:
        with self._lock:
            self._records.append(metric)
        logger.info(
            "llm_call model=%s provider=%s version=%s schema=%s status=%s "
            "tokens_in=%d tokens_out=%d latency_ms=%.1f cost_usd=%.6f cached=%s",
            metric.model,
            metric.provider,
            metric.prompt_version,
            metric.schema_name,
            metric.status,
            metric.input_tokens,
            metric.output_tokens,
            metric.latency_ms,
            metric.cost_usd,
            metric.cached,
        )

    def total_cost_usd(self) -> float:
        with self._lock:
            return round(sum(r.cost_usd for r in self._records if not r.cached), 8)

    def check_budget(self, max_budget_usd: float) -> None:
        """Fail fast before issuing a paid call when budget cap is reached."""
        if max_budget_usd <= 0:
            return
        spent = self.total_cost_usd()
        if spent >= max_budget_usd:
            raise BudgetExceededError(
                f"LLM budget cap reached: spent ${spent:.4f} >= limit ${max_budget_usd:.4f}"
            )

    def records(self) -> list[CallMetric]:
        with self._lock:
            return list(self._records)

    def clear(self) -> None:
        with self._lock:
            self._records.clear()

    def summary(self) -> dict[str, Any]:
        """Compute aggregate stats including median and p95 latency."""
        with self._lock:
            items = list(self._records)
        if not items:
            return {
                "total_calls": 0,
                "ok_calls": 0,
                "failed_calls": 0,
                "cache_hits": 0,
                "cache_hit_rate": 0.0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_cost_usd": 0.0,
                "median_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
            }

        latencies = sorted(r.latency_ms for r in items)
        n = len(latencies)
        mid = n // 2
        median = latencies[mid] if n % 2 == 1 else (latencies[mid - 1] + latencies[mid]) / 2.0
        p95_idx = min(n - 1, math.ceil(0.95 * n) - 1)
        cache_hits = sum(1 for r in items if r.cached)
        ok_calls = sum(1 for r in items if r.status == "ok")
        failed_calls = n - ok_calls

        return {
            "total_calls": n,
            "ok_calls": ok_calls,
            "failed_calls": failed_calls,
            "cache_hits": cache_hits,
            "cache_hit_rate": round(cache_hits / n, 4),
            "total_input_tokens": sum(r.input_tokens for r in items),
            "total_output_tokens": sum(r.output_tokens for r in items),
            "total_cost_usd": round(sum(r.cost_usd for r in items if not r.cached), 8),
            "median_latency_ms": round(median, 2),
            "p95_latency_ms": round(latencies[p95_idx], 2),
        }


_DEFAULT_LEDGER = TelemetryLedger()


def get_telemetry() -> TelemetryLedger:
    """Return the process-wide LLM telemetry ledger."""
    return _DEFAULT_LEDGER
