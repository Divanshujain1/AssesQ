"""Sentence-aware packing. Ported from HHG Task 2 with regex fallback."""

from __future__ import annotations

import logging
import re

from .config import load_chunking_config, make_chunk

STRATEGY = "semantic"
logger = logging.getLogger(__name__)
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _params() -> int:
    return int(load_chunking_config()["semantic"]["max_chars"])


def split_sentences(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []
    parts = [s.strip() for s in _SENTENCE_RE.split(text) if s.strip()]
    return parts if parts else [text]


def chunk_semantic(record: dict) -> list[dict]:
    max_chars = _params()
    sentences = split_sentences(record["text"])
    if not sentences:
        return []

    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if not current:
            current = sentence
            continue
        candidate = f"{current} {sentence}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)

    return [
        make_chunk(record, piece, i, STRATEGY)
        for i, piece in enumerate(chunks)
        if piece
    ]
