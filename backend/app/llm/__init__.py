"""Owner: P2 - Unified multi-provider LLM client package.

Public entry points consumed by P2, P3, and P4:
    - complete(model, prompt, schema, ...) -> LLMResult
    - LLMClient, LLMResult
    - get_llm_config()
    - get_telemetry()
"""

from app.llm.client import LLMClient, LLMResult, complete, get_default_client
from app.llm.config import LLMConfig, get_llm_config
from app.llm.telemetry import TelemetryLedger, get_telemetry

__all__ = [
    "LLMClient",
    "LLMConfig",
    "LLMResult",
    "TelemetryLedger",
    "complete",
    "get_default_client",
    "get_llm_config",
    "get_telemetry",
]
