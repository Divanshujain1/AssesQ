"""Owner: P2 - OpenAI adapter (uses official openai SDK).

Uses JSON object response mode so structured Pydantic parsing is reliable.
Model names and API keys come strictly from LLMConfig / environment.
"""

from __future__ import annotations

from app.llm.providers.base import RawProviderResponse
from app.llm.telemetry import approx_token_count


class OpenAIAdapter:
    """Adapter for OpenAI chat completion models."""

    family = "openai"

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
            raise RuntimeError("OPENAI_API_KEY is not configured.")

        from openai import OpenAI

        client = OpenAI(api_key=self._api_key, timeout=timeout_seconds)
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            temperature=temperature,
            max_tokens=max_output_tokens,
            response_format={"type": "json_object"},
        )
        choice = response.choices[0].message.content or ""
        usage = getattr(response, "usage", None)
        input_tokens = int(getattr(usage, "prompt_tokens", 0) or approx_token_count(prompt))
        output_tokens = int(getattr(usage, "completion_tokens", 0) or approx_token_count(choice))
        return RawProviderResponse(
            text=choice,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            provider=self.family,
            model=model,
        )
