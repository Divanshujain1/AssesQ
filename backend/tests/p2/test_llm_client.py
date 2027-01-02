"""Owner: P2 - Tests for unified LLMClient, MOCK mode, caching, retry, timeout, and budget."""

from __future__ import annotations

import time
from pathlib import Path

from pydantic import BaseModel

from app.llm.cache import LLMCache
from app.llm.client import LLMClient
from app.llm.config import LLMConfig, infer_provider_family
from app.llm.prompts.registry import load_prompt
from app.llm.providers.base import RawProviderResponse
from app.llm.telemetry import TelemetryLedger


class SampleSchema(BaseModel):
    answer: str
    score: int


class SequenceAdapter:
    """Fake adapter returning scripted raw responses to test retry/timeout paths."""

    def __init__(self, family: str, responses: list[object]) -> None:
        self.family = family
        self._responses = list(responses)
        self.calls = 0

    def generate(self, **kwargs) -> RawProviderResponse:
        self.calls += 1
        item = self._responses.pop(0) if self._responses else self._responses
        if isinstance(item, Exception):
            raise item
        if callable(item):
            return item()
        return item  # type: ignore[return-value]


def _make_client(tmp_path: Path, *, mock_mode: bool = True, adapters=None, **overrides) -> LLMClient:
    cfg = LLMConfig(
        mock_mode=mock_mode,
        cache_dir=str(tmp_path / "cache"),
        solver_data_dir=str(tmp_path / "solver"),
        max_retries=overrides.get("max_retries", 2),
        timeout_seconds=overrides.get("timeout_seconds", 2.0),
        max_budget_usd=overrides.get("max_budget_usd", 5.0),
    )
    return LLMClient(
        config=cfg,
        cache=LLMCache(cache_dir=tmp_path / "cache", enabled=True),
        telemetry=TelemetryLedger(),
        adapters=adapters,
    )


def test_mock_mode_returns_validated_output_and_caches(tmp_path: Path) -> None:
    client = _make_client(tmp_path, mock_mode=True)
    first = client.complete("gemini-2.5-flash", "hello", SampleSchema)
    second = client.complete("gemini-2.5-flash", "hello", SampleSchema)

    assert first.status == "ok"
    assert isinstance(first.data, SampleSchema)
    assert first.labelled_mock is True
    assert first.cached is False

    assert second.status == "ok"
    assert second.cached is True
    assert second.cost_usd == 0.0

    summary = client.telemetry.summary()
    assert summary["total_calls"] == 2
    assert summary["cache_hits"] == 1
    assert summary["cache_hit_rate"] == 0.5


def test_malformed_json_retries_and_succeeds(tmp_path: Path) -> None:
    adapter = SequenceAdapter(
        "gemini",
        [
            RawProviderResponse(text="not json at all", input_tokens=10, output_tokens=5),
            RawProviderResponse(
                text='```json\n{"answer": "ok", "score": 9}\n```',
                input_tokens=10,
                output_tokens=12,
            ),
        ],
    )
    client = _make_client(tmp_path, mock_mode=False, adapters={"gemini": adapter}, max_retries=2)
    result = client.complete("gemini-2.5-flash", "question", SampleSchema)

    assert result.status == "ok"
    assert result.data == SampleSchema(answer="ok", score=9)
    assert result.attempts == 2
    assert adapter.calls == 2
    assert result.cost_usd > 0.0


def test_exhausted_retries_return_failed_not_zero(tmp_path: Path) -> None:
    adapter = SequenceAdapter(
        "openai",
        [
            RawProviderResponse(text="{bad", input_tokens=5, output_tokens=2),
            RawProviderResponse(text='{"wrong": 1}', input_tokens=5, output_tokens=2),
        ],
    )
    client = _make_client(tmp_path, mock_mode=False, adapters={"openai": adapter}, max_retries=1)
    result = client.complete("gpt-4.1-mini", "question", SampleSchema)

    assert result.status == "failed"
    assert result.data is None
    assert result.attempts == 2
    assert "invalid_structured_output" in (result.error or "")
    # Failed calls must NOT be cached.
    assert client.telemetry.summary()["failed_calls"] == 1


def test_timeout_surfaces_clean_failure(tmp_path: Path) -> None:
    def _slow() -> RawProviderResponse:
        time.sleep(0.6)
        return RawProviderResponse(text='{"answer": "late", "score": 1}')

    adapter = SequenceAdapter("anthropic", [_slow])
    client = _make_client(
        tmp_path,
        mock_mode=False,
        adapters={"anthropic": adapter},
        max_retries=0,
        timeout_seconds=0.1,
    )
    result = client.complete("claude-3-5-haiku-latest", "q", SampleSchema)

    assert result.status == "failed"
    assert "timeout" in (result.error or "")


def test_budget_circuit_breaker_blocks_over_cap_call(tmp_path: Path) -> None:
    adapter = SequenceAdapter(
        "openai",
        [
            RawProviderResponse(
                text='{"answer": "a", "score": 5}',
                input_tokens=500_000,
                output_tokens=500_000,
            ),
        ],
    )
    client = _make_client(
        tmp_path,
        mock_mode=False,
        adapters={"openai": adapter},
        max_budget_usd=0.01,
    )
    first = client.complete("gpt-4.1-mini", "q1", SampleSchema)
    second = client.complete("gpt-4.1-mini", "q2", SampleSchema)

    assert first.status == "ok"
    assert second.status == "failed"
    assert "budget_exceeded" in (second.error or "")


def test_prompt_registry_hashes_and_renders_safely() -> None:
    prompt = load_prompt("solver", version="v1")
    assert prompt.version_tag.startswith("v1#")
    rendered = prompt.render(
        question_id="q1",
        question_type="code",
        marks=10,
        time_minutes=20,
        question_text="Handle dict {} safely.",
    )
    assert "Handle dict {} safely." in rendered
    assert "Private Rubric" not in rendered
    assert "Private Reference Key" not in rendered


def test_infer_provider_family_covers_all_families() -> None:
    assert infer_provider_family("gemini-2.5-flash") == "gemini"
    assert infer_provider_family("gpt-4.1-mini") == "openai"
    assert infer_provider_family("claude-3-5-haiku-latest") == "anthropic"
    assert infer_provider_family("mock-model") == "mock"
