"""Owner: P2 - Anthropic Claude adapter (uses official anthropic SDK).

Model names and API keys come strictly from LLMConfig / environment.
"""

from __future__ import annotations

from app.llm.providers.base import RawProviderResponse
from app.llm.telemetry import approx_token_count


class AnthropicAdapter:
    """Adapter for Anthropic Claude models."""

    family = "anthropic"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    def generate(
        self,
        *,
        model: str,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.0,
        max_output_tokens: int = 2048,
        timeout_seconds: float = 30.0,
    ) -> RawProviderResponse:
        if not self._api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not configured.")

        from anthropic import Anthropic

        client = Anthropic(api_key=self._api_key, timeout=timeout_seconds)
        kwargs: dict[str, object] = {
            "model": model,
            "max_tokens": max_output_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system

        response = client.messages.create(**kwargs)  # type: ignore[arg-type]
        parts = [
            getattr(block, "text", "")
            for block in getattr(response, "content", [])
            if getattr(block, "type", "") == "text"
        ]
        text = "\n".join(p for p in parts if p)
        usage = getattr(response, "usage", None)
        input_tokens = int(getattr(usage, "input_tokens", 0) or approx_token_count(prompt))
        output_tokens = int(getattr(usage, "output_tokens", 0) or approx_token_count(text))
        return RawProviderResponse(
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            provider=self.family,
            model=model,
        )
