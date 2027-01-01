"""Owner: P3 - RAG knobs loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


FORBIDDEN_DOC_KINDS = frozenset(
    {"answer_key", "hidden_tests", "grading_vault", "rubric_key"}
)

DEFAULT_CHUNKING = {
    "fixed_overlap": {"size_chars": 512, "overlap_chars": 64},
    "semantic": {"max_chars": 512},
    "metadata_aware": {"split_threshold_chars": 800},
    "token_window": {"size_tokens": 80, "overlap_tokens": 16},
    "structure_aware": {"max_chars": 512},
    "recursive": {"max_chars": 512},
}

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QDRANT_PATH = str(BACKEND_ROOT / "data" / "rag" / "qdrant_local")
DEFAULT_STAMP_PATH = str(BACKEND_ROOT / "data" / "rag" / "index_stamp.json")


@dataclass(frozen=True)
class RagSettings:
    collection_name: str
    vector_size: int
    embedding_backend: str
    embedding_model: str
    chunk_strategy: str
    retrieve_top_k: int
    dense_candidates: int
    bm25_candidates: int
    qdrant_url: str | None
    qdrant_api_key: str | None
    qdrant_path: str | None
    store_backend: str
    stamp_path: str
    enable_flashrank: bool


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _truthy(name: str, default: str = "false") -> bool:
    return _env(name, default).lower() in {"1", "true", "yes", "on"}


def hash_backend_allowed() -> bool:
    if _env("RAG_EMBEDDING_BACKEND").lower() != "hash":
        return False
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return True
    return _truthy("RAG_ALLOW_HASH")


def load_settings() -> RagSettings:
    qdrant_url = _env("QDRANT_URL") or None
    qdrant_path = _env("QDRANT_PATH") or None
    store_backend = _env("RAG_STORE", "").lower()
    if not store_backend:
        if qdrant_url or qdrant_path:
            store_backend = "qdrant"
        else:
            store_backend = "memory"

    embedding_backend = _env("RAG_EMBEDDING_BACKEND", "bge").lower() or "bge"
    retrieve_top_k = int(_env("RAG_TOP_K", "5"))
    retrieve_top_k = min(max(retrieve_top_k, 4), 6)

    return RagSettings(
        collection_name=_env("QDRANT_COLLECTION", "assessiq_course_chunks"),
        vector_size=int(_env("RAG_VECTOR_SIZE", "384")),
        embedding_backend=embedding_backend,
        embedding_model=_env("RAG_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5"),
        chunk_strategy=_env("RAG_CHUNK_STRATEGY", "structure_aware"),
        retrieve_top_k=retrieve_top_k,
        dense_candidates=int(_env("RAG_DENSE_CANDIDATES", "12")),
        bm25_candidates=int(_env("RAG_BM25_CANDIDATES", "12")),
        qdrant_url=qdrant_url,
        qdrant_api_key=_env("QDRANT_API_KEY") or None,
        qdrant_path=qdrant_path,
        store_backend=store_backend,
        stamp_path=_env("RAG_INDEX_STAMP", DEFAULT_STAMP_PATH),
        enable_flashrank=_truthy("RAG_ENABLE_FLASHRANK", "true"),
    )
