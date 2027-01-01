"""Owner: P2 - Common protocol for all LLM provider adapters.

WHY THIS FILE EXISTS (Study Note):
Using a single Protocol (interface) means Gemini, OpenAI, Anthropic, and Mock
look identical to the rest of the codebase. Adding a new provider tomorrow
(e.g., Groq or a local vLLM server) takes one file — zero changes to callers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class RawProviderResponse:
    """Normalized text + token usage returned by any provider adapter."""

    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    provider: str = "unknown"
    model: str = "unknown"


class ProviderAdapter(Protocol):
    """Interface implemented by every live provider adapter."""

    family: str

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
        """Invoke the remote model and return raw text + usage counts."""
        ...
