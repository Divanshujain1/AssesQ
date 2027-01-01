"""Owner: P2 - Deterministic response cache for cost & latency control.

WHY THIS FILE EXISTS (Study Note):
During stress-testing and faculty demos, hitting the same question + model +
prompt version repeatedly wastes API credits and adds seconds of latency.
Caching by a SHA-256 fingerprint of ALL inputs that affect the answer:
    (model, prompt_version, system, prompt, schema_name, temperature)
guarantees:
  - Identical re-runs return instantly at $0.00 cost.
  - Editing a prompt version or changing temperature cleanly misses the cache
    so stale outputs are NEVER returned silently.
  - Failed calls are NEVER cached (so transient outages retry cleanly).
"""

from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path
from typing import Any


def build_cache_key(
    *,
    model: str,
    prompt_version: str,
    system: str | None,
    prompt: str,
    schema_name: str,
    temperature: float,
    extra: str = "",
) -> str:
    """Produce a deterministic SHA-256 key covering every semantic input."""
    payload = json.dumps(
        {
            "model": model,
            "prompt_version": prompt_version,
            "system": system or "",
            "prompt": prompt,
            "schema_name": schema_name,
            "temperature": round(float(temperature), 4),
            "extra": extra,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class LLMCache:
    """Thread-safe in-memory cache with optional local JSON file persistence."""

    def __init__(self, cache_dir: str | Path | None = None, enabled: bool = True) -> None:
        self.enabled = enabled
        self._lock = threading.Lock()
        self._memory: dict[str, dict[str, Any]] = {}
        self._cache_file: Path | None = None
        if cache_dir is not None:
            path = Path(cache_dir)
            path.mkdir(parents=True, exist_ok=True)
            self._cache_file = path / "responses.json"
            self._load()

    def _load(self) -> None:
        if not self._cache_file or not self._cache_file.exists():
            return
        try:
            data = json.loads(self._cache_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._memory = data
        except Exception:
            # Corrupted local cache must never break production calls.
            self._memory = {}

    def _persist(self) -> None:
        if not self._cache_file:
            return
        tmp = self._cache_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._memory, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self._cache_file)

    def get(self, key: str) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        with self._lock:
            entry = self._memory.get(key)
            return dict(entry) if entry is not None else None

    def set(self, key: str, value: dict[str, Any]) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._memory[key] = dict(value)
            try:
                self._persist()
            except OSError:
                # In read-only containers keep in-memory cache working.
                pass

    def clear(self) -> None:
        with self._lock:
            self._memory.clear()
            if self._cache_file and self._cache_file.exists():
                self._cache_file.unlink(missing_ok=True)
