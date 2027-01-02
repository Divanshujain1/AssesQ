"""Owner: P3 - Reciprocal Rank Fusion + FlashRank reranking (top 4-6 chunks)."""

from __future__ import annotations

from typing import Any

from app.rag.config import load_settings

_RANKER = None


def reciprocal_rank_fusion(
    ranked_lists: list[list[dict[str, Any]]],
    k: int = 60,
) -> list[dict[str, Any]]:
    scores: dict[str, float] = {}
    best: dict[str, dict[str, Any]] = {}
    for ranked in ranked_lists:
        for rank, item in enumerate(ranked, start=1):
            chunk_id = item["chunk_id"]
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
            previous = best.get(chunk_id)
            if previous is None or float(item.get("score") or 0) > float(
                previous.get("score") or 0
            ):
                best[chunk_id] = item
    fused = []
    for chunk_id, score in scores.items():
        fused.append({**best[chunk_id], "rrf_score": score})
    fused.sort(key=lambda item: item["rrf_score"], reverse=True)
    return fused


def _flashrank_ranker():
    global _RANKER
    if _RANKER is None:
        from flashrank import Ranker

        _RANKER = Ranker()
    return _RANKER


def maybe_flashrank(query: str, chunks: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    if not chunks:
        return []
    settings = load_settings()
    if not settings.enable_flashrank:
        return chunks[:top_k]
    try:
        from flashrank import RerankRequest
    except ImportError as exc:
        raise RuntimeError(
            "FlashRank is required for reranked retrieval. "
            "Install backend/requirements/requirements-p3.txt or set "
            "RAG_ENABLE_FLASHRANK=false."
        ) from exc

    ranker = _flashrank_ranker()
    passages = [
        {"id": chunk["chunk_id"], "text": chunk["text"], "meta": chunk}
        for chunk in chunks
    ]
    reranked = ranker.rerank(RerankRequest(query=query, passages=passages))
    out: list[dict[str, Any]] = []
    for item in reranked[:top_k]:
        meta = item.get("meta") or {}
        chunk_id = item.get("id") or meta.get("chunk_id")
        merged = {**meta, "chunk_id": chunk_id, "rerank_score": item.get("score")}
        if not merged.get("text"):
            original = next((c for c in chunks if c["chunk_id"] == chunk_id), None)
            if original:
                merged = {**original, "rerank_score": item.get("score")}
        out.append(merged)
    return out or chunks[:top_k]
