"""Owner: P2 - Structured JSON extraction, Pydantic validation, timeout & bounded retry.

WHY THIS FILE EXISTS (Study Note):
LLMs sometimes wrap JSON in ```json ... ``` fences, add chatty preambles, or
drop a required field. Never trust raw strings from an LLM:
  1. Extract the JSON object cleanly.
  2. Validate against the exact Pydantic schema.
  3. Enforce a hard per-call timeout (so one hung API never blocks a worker).
  4. Retry a bounded number of times on transient errors or malformed JSON.
  5. If all retries fail, return status="failed" with a clear error message —
     NEVER silently return 0 or fabricated data.
"""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Callable, TypeVar

from pydantic import BaseModel, ValidationError

from app.llm.providers.base import RawProviderResponse

SchemaT = TypeVar("SchemaT", bound=BaseModel)

_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from possibly fenced LLM output."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("LLM returned empty response.")

    # Try 1: Best case — model returned clean, pure JSON.
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Try 2: Common quirk — model wrapped JSON inside ```json ... ``` markdown fences.
    fence = _FENCE_RE.search(text)
    if fence:
        parsed = json.loads(fence.group(1))
        if isinstance(parsed, dict):
            return parsed

    # Try 3: Last resort — model added chatty text before/after the JSON object.
    # Slice from the very first '{' to the very last '}' and try parsing that.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("No valid JSON object found in LLM output.")


def invoke_with_timeout(
    fn: Callable[[], RawProviderResponse],
    timeout_seconds: float,
) -> RawProviderResponse:
    """Run a provider call with a hard wall-clock timeout."""
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(fn)
    try:
        return future.result(timeout=timeout_seconds)
    except FuturesTimeoutError as exc:
        raise TimeoutError(f"LLM call timed out after {timeout_seconds:.1f}s") from exc
    finally:
        # Non-blocking shutdown so a stuck socket does not hang the caller thread.
        executor.shutdown(wait=False, cancel_futures=True)


def run_structured_with_retries(
    *,
    call_fn: Callable[[], RawProviderResponse],
    schema: type[SchemaT],
    max_retries: int,
    timeout_seconds: float,
    backoff_base_seconds: float = 0.05,
) -> tuple[SchemaT | None, RawProviderResponse | None, str | None, int]:
    """Invoke call_fn, parse + validate JSON, retry up to max_retries.

    Returns: (validated_model_or_none, last_raw_response, error_string_or_none, attempts)
    """
    attempts = 0
    last_raw: RawProviderResponse | None = None
    last_error = "no attempt made"

    # Exponential backoff: wait 0.25s, then 0.5s, then 1.0s... so we don't hammer
    # a temporarily overloaded API with rapid-fire retries.
    for attempt in range(max(0, max_retries) + 1):
        attempts = attempt + 1
        try:
            raw = invoke_with_timeout(call_fn, timeout_seconds)
            last_raw = raw
            # Parse text -> dict -> strict Pydantic model (checks every field & type).
            parsed_dict = extract_json_object(raw.text)
            validated = schema.model_validate(parsed_dict)
            return validated, raw, None, attempts
        except TimeoutError as exc:
            # Slow/hung provider socket — record clearly instead of waiting forever.
            last_error = f"timeout: {exc}"
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            # Model replied, but forgot a required field or returned broken JSON.
            last_error = f"invalid_structured_output: {exc}"
        except Exception as exc:
            # Network drop, 429 rate limit, 500 server error, or missing API key.
            last_error = f"provider_error: {type(exc).__name__}: {exc}"

        if attempt < max_retries and backoff_base_seconds > 0:
            time.sleep(backoff_base_seconds * (2**attempt))

    return None, last_raw, last_error, attempts
