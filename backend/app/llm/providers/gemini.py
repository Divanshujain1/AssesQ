"""Owner: P2 - Google Gemini adapter (uses google-genai SDK).

All model names and API keys come strictly from LLMConfig / environment.
SDK import is lazy so offline dev & CI work with LLM_MOCK=true.
"""

from __future__ import annotations

from app.llm.providers.base import RawProviderResponse
from app.llm.telemetry import approx_token_count


class GeminiAdapter:
    """Adapter for Google Gemini models via the official google-genai SDK."""

    family = "gemini"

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
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self._api_key)
        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            response_mime_type="application/json",
            system_instruction=system or None,
        )
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=config,
        )
        text = getattr(response, "text", None) or ""
        usage = getattr(response, "usage_metadata", None)
        input_tokens = int(getattr(usage, "prompt_token_count", 0) or approx_token_count(prompt))
        output_tokens = int(getattr(usage, "candidates_token_count", 0) or approx_token_count(text))
        return RawProviderResponse(
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            provider=self.family,
            model=model,
        )
