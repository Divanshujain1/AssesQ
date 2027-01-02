"""Owner: P3 - Development-only D9 relevance calibration. Does not score holdout sets."""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

from tests.p3.acceptance.d9_investigate import rank_unfiltered
from tests.p3.acceptance.runner import (
    BACKEND_ROOT,
    QDRANT_URL,
    REPO_ROOT,
    configure_runtime,
    qdrant_ready,
    reset_runtime,
    run_ingestion,
)

RESULTS_DIR = REPO_ROOT / "docs" / "p3_acceptance" / "d9_investigation"
TOP_K = 5


def _cosine(left: list[float], right: list[float]) -> float:
    return float(sum(a * b for a, b in zip(left, right)))


def _identifier_like(query: str) -> bool:
    from app.rag.relevance import TOKEN_RE

    raw = query or ""
    tokens = TOKEN_RE.findall(raw)
    if any("_" in token for token in tokens):
        return True
    letters = [ch for ch in raw if ch.isalpha()]
    if letters and all(ch.isupper() for ch in letters) and len(tokens) >= 2:
        return True
    return False


def ensure_index() -> dict[str, Any]:
    from app.rag.store import get_store
    from tests.p3.acceptance.generate import generate_all, write_ground_truth

    work = BACKEND_ROOT / "data" / "p3_acceptance_runtime"
    work.mkdir(parents=True, exist_ok=True)
    configure_runtime(work)
    write_ground_truth()
    try:
        chunks = get_store().list_course_chunks("dsa-101", institution_id="northbridge")
    except Exception:
        chunks = []
    if chunks:
        return {"reused_existing_index": True, "dsa_chunk_count": len(chunks)}
    files = generate_all()
    reset_runtime()
    ingest_report = run_ingestion(files)
    ingest_report.pop("_papers_full", None)
    ingest_report.pop("_docs", None)
    return {
        "reused_existing_index": False,
        "ingestion_token_hits": ingest_report.get("extraction_accuracy", {}).get("token_hits"),
    }


def score_query(item: dict[str, Any]) -> dict[str, Any]:
    from app.rag.bm25_index import search_bm25
    from app.rag.embeddings import embed_query, embed_texts
    from app.rag.relevance import overlap_count
    from app.rag.store import get_store

    query = item["query"]
    course_id = item["course_id"]
    institution_id = item["institution_id"]
    query_vec = embed_query(query)
    corpus = get_store().list_course_chunks(course_id, institution_id=institution_id)
    corpus_vectors = embed_texts([chunk.get("text") or "" for chunk in corpus]) if corpus else []
    corpus_cosines = [_cosine(query_vec, vector) for vector in corpus_vectors]
    median_corpus = statistics.median(corpus_cosines) if corpus_cosines else None
    by_id = {chunk["chunk_id"]: score for chunk, score in zip(corpus, corpus_cosines)}

    unfiltered = rank_unfiltered(
        course_id,
        query,
        institution_id=institution_id,
        top_k=TOP_K,
        mode="rerank",
    )
    dense = rank_unfiltered(course_id, query, institution_id=institution_id, top_k=TOP_K, mode="dense")
    lexical = search_bm25(course_id, query, 12, institution_id=institution_id)
    top = unfiltered[0] if unfiltered else {}
    top_cosine = by_id.get(top.get("chunk_id")) if top else None
    dense_top = dense[0] if dense else {}
    dense_second = dense[1] if len(dense) > 1 else {}
    relevant_rank = None
    relevant_cosine = None
    if not item.get("unsupported"):
        for rank, hit in enumerate(unfiltered, start=1):
            text = (hit.get("text") or "").lower()
            if any(token.lower() in text for token in item.get("relevant_tokens") or []):
                relevant_rank = rank
                relevant_cosine = by_id.get(hit.get("chunk_id"))
                break
    hit_blob = " ".join(hit.get("text") or "" for hit in unfiltered)
    return {
        "id": item["id"],
        "kind": item.get("kind"),
        "query": query,
        "unsupported": bool(item.get("unsupported")),
        "identifier_like": _identifier_like(query),
        "unfiltered_count": len(unfiltered),
        "relevant_rank_unfiltered": relevant_rank,
        "top_source": top.get("source"),
        "top_overlap": overlap_count(query, top.get("text") or "") if top else 0,
        "returned_overlap": overlap_count(query, hit_blob) if unfiltered else 0,
        "top_cosine": top_cosine,
        "max_top5_cosine": max((by_id.get(hit["chunk_id"], 0.0) for hit in unfiltered), default=None),
        "relevant_cosine": relevant_cosine,
        "median_corpus_cosine": median_corpus,
        "margin_top_minus_median": (None if top_cosine is None or median_corpus is None else top_cosine - median_corpus),
        "dense_top_cosine": dense_top.get("score"),
        "dense_gap_top1_top2": (
            None
            if not dense_top or not dense_second
            else float(dense_top.get("score") or 0) - float(dense_second.get("score") or 0)
        ),
        "bm25_top_score": lexical[0]["score"] if lexical else 0.0,
        "bm25_hit_count": len(lexical),
        "rerank_top_score": top.get("rerank_score"),
        "hit_sources": [hit.get("source") for hit in unfiltered],
    }


def _summary(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    values = [float(row[key]) for row in rows if row.get(key) is not None]
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "min": min(values),
        "max": max(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "values": values,
    }


def run_calibration() -> dict[str, Any]:
    from tests.p3.acceptance.catalog import development_relevance_queries

    if not qdrant_ready():
        raise RuntimeError(f"Qdrant is not reachable at {QDRANT_URL}")
    index_info = ensure_index()
    rows = [score_query(item) for item in development_relevance_queries()]
    supported = [row for row in rows if not row["unsupported"]]
    unsupported = [row for row in rows if row["unsupported"]]
    payload = {
        "purpose": "Development-only calibration for D9. Independent holdout and the 20 paraphrases were not scored.",
        "index": index_info,
        "rows": rows,
        "supported": {
            "n": len(supported),
            "unfiltered_recall_at_5": (
                sum(1 for row in supported if row["relevant_rank_unfiltered"] is not None) / len(supported)
                if supported
                else None
            ),
            "top_cosine": _summary(supported, "top_cosine"),
            "margin_top_minus_median": _summary(supported, "margin_top_minus_median"),
            "dense_gap_top1_top2": _summary(supported, "dense_gap_top1_top2"),
            "rerank_top_score": _summary(supported, "rerank_top_score"),
            "bm25_top_score": _summary(supported, "bm25_top_score"),
            "returned_overlap": _summary(supported, "returned_overlap"),
        },
        "unsupported": {
            "n": len(unsupported),
            "top_cosine": _summary(unsupported, "top_cosine"),
            "margin_top_minus_median": _summary(unsupported, "margin_top_minus_median"),
            "dense_gap_top1_top2": _summary(unsupported, "dense_gap_top1_top2"),
            "rerank_top_score": _summary(unsupported, "rerank_top_score"),
            "bm25_top_score": _summary(unsupported, "bm25_top_score"),
            "returned_overlap": _summary(unsupported, "returned_overlap"),
        },
        "overlap_regions": {
            "top_cosine": {
                "supported_min": min((row["top_cosine"] for row in supported if row["top_cosine"] is not None), default=None),
                "unsupported_max": max((row["top_cosine"] for row in unsupported if row["top_cosine"] is not None), default=None),
            },
            "margin": {
                "supported_min": min((row["margin_top_minus_median"] for row in supported if row["margin_top_minus_median"] is not None), default=None),
                "unsupported_max": max((row["margin_top_minus_median"] for row in unsupported if row["margin_top_minus_median"] is not None), default=None),
            },
            "rerank": {
                "supported_min": min((row["rerank_top_score"] for row in supported if row["rerank_top_score"] is not None), default=None),
                "unsupported_max": max((row["rerank_top_score"] for row in unsupported if row["rerank_top_score"] is not None), default=None),
            },
        },
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "development_calibration.json").write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return payload


if __name__ == "__main__":
    print(json.dumps(run_calibration(), indent=2, default=str))
