"""Owner: P3 - BGE-small-en-v1.5 CPU embeddings. Hash vectors are test-only."""

from __future__ import annotations

import hashlib
import math
import os
import re
from functools import lru_cache

from app.rag.config import BGE_QUERY_PREFIX, hash_backend_allowed, load_settings

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_MODEL = None
_MODEL_ID = None


def _l2_normalize(values: list[float]) -> list[float]:
    mag = math.sqrt(sum(v * v for v in values))
    if mag == 0:
        return values
    return [v / mag for v in values]


def hash_embed(text: str, dim: int) -> list[float]:
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall((text or "").lower())
    if not tokens:
        tokens = ["empty"]
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vec[idx] += sign
    return _l2_normalize(vec)


def resolve_backend() -> str:
    settings = load_settings()
    backend = settings.embedding_backend
    if backend == "hash":
        if not hash_backend_allowed():
            raise RuntimeError(
                "Hash embeddings are restricted to pytest or RAG_ALLOW_HASH=1. "
                "Use RAG_EMBEDDING_BACKEND=bge with BAAI/bge-small-en-v1.5."
            )
        return "hash"
    if backend in {"bge", "auto"}:
        return "bge"
    raise RuntimeError(f"Unsupported RAG_EMBEDDING_BACKEND={backend!r}")


def embedding_identity() -> dict[str, str | int]:
    settings = load_settings()
    backend = resolve_backend()
    model = "hash-sha256" if backend == "hash" else settings.embedding_model
    return {
        "backend": backend,
        "model": model,
        "vector_size": settings.vector_size,
    }


def _load_sentence_model():
    global _MODEL, _MODEL_ID
    settings = load_settings()
    if _MODEL is not None and _MODEL_ID == settings.embedding_model:
        return _MODEL
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "sentence-transformers is required for BGE embeddings. "
            "Install backend/requirements/requirements-p3.txt."
        ) from exc
    _MODEL = SentenceTransformer(settings.embedding_model)
    _MODEL_ID = settings.embedding_model
    dim_fn = getattr(_MODEL, "get_embedding_dimension", None) or _MODEL.get_sentence_embedding_dimension
    dim = int(dim_fn())
    if dim != settings.vector_size:
        raise RuntimeError(
            f"{settings.embedding_model} dim {dim} != RAG_VECTOR_SIZE {settings.vector_size}"
        )
    return _MODEL


def _assert_dims(vectors: list[list[float]]) -> None:
    expected = load_settings().vector_size
    for vector in vectors:
        if len(vector) != expected:
            raise RuntimeError(
                f"Embedding dim {len(vector)} != RAG_VECTOR_SIZE {expected}"
            )


def embed_texts(texts: list[str], *, is_query: bool = False) -> list[list[float]]:
    backend = resolve_backend()
    settings = load_settings()
    if backend == "hash":
        vectors = [hash_embed(text, settings.vector_size) for text in texts]
        _assert_dims(vectors)
        return vectors

    model = _load_sentence_model()
    payload = texts
    if is_query:
        payload = [f"{BGE_QUERY_PREFIX}{text}" for text in texts]
    encoded = model.encode(payload, normalize_embeddings=True, show_progress_bar=False)
    vectors = [row.tolist() for row in encoded]
    _assert_dims(vectors)
    return vectors


def embed_query(text: str) -> list[float]:
    trimmed = (text or "").strip()
    if not trimmed:
        raise ValueError("Cannot embed empty query text")
    return embed_texts([trimmed], is_query=True)[0]


@lru_cache(maxsize=1)
def embedding_backend_name() -> str:
    return resolve_backend()


def reset_embedding_cache() -> None:
    global _MODEL, _MODEL_ID
    _MODEL = None
    _MODEL_ID = None
    embedding_backend_name.cache_clear()
