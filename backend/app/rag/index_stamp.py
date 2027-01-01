"""Owner: P3 - Persist embedding identity so mixed models cannot share an index."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.rag.config import load_settings
from app.rag.embeddings import embedding_identity

_MEMORY_STAMP: dict[str, Any] | None = None


def _stamp_path() -> Path:
    return Path(load_settings().stamp_path)


def read_stamp() -> dict[str, Any] | None:
    settings = load_settings()
    if settings.store_backend == "memory":
        return _MEMORY_STAMP
    path = _stamp_path()
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_stamp(identity: dict[str, Any] | None = None) -> dict[str, Any]:
    global _MEMORY_STAMP
    payload = identity or embedding_identity()
    settings = load_settings()
    if settings.store_backend == "memory":
        _MEMORY_STAMP = payload
        return payload
    path = _stamp_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def clear_stamp() -> None:
    global _MEMORY_STAMP
    _MEMORY_STAMP = None
    path = _stamp_path()
    if path.is_file():
        path.unlink()


def assert_compatible_index() -> dict[str, Any]:
    current = embedding_identity()
    existing = read_stamp()
    if existing is None:
        return write_stamp(current)
    keys = ("backend", "model", "vector_size")
    mismatch = {
        key: (existing.get(key), current.get(key))
        for key in keys
        if existing.get(key) != current.get(key)
    }
    if mismatch:
        raise RuntimeError(
            "Refusing to mix embedding models in the same index: "
            f"{mismatch}. Reset the collection before changing models."
        )
    return existing
