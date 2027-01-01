"""Owner: P3 - Evaluation-only D9 investigation. Does not change production retrieve."""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path
from typing import Any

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
MODES = ("dense", "bm25", "hybrid", "rerank")
TOP_K = 5


def _contains_any(text: str, tokens: list[str]) -> bool:
    haystack = text or ""
    return any(token and token.lower() in haystack.lower() for token in tokens)


def rank_unfiltered(
    course_id: str,
    query: str,
    *,
    institution_id: str | None,
    top_k: int,
    mode: str,
) -> list[dict[str, Any]]:
    from app.rag.bm25_index import search_bm25
    from app.rag.config import load_settings
    from app.rag.embeddings import embed_query
    from app.rag.index_stamp import assert_compatible_index
    from app.rag.retriever import resolve_institution_scope
    from app.rag.rrf_rerank import maybe_flashrank, reciprocal_rank_fusion
    from app.rag.store import get_store

    institution_id = resolve_institution_scope(course_id, institution_id)
    assert_compatible_index()
    settings = load_settings()
    store = get_store()
    dense_hits: list[dict[str, Any]] = []
    lexical_hits: list[dict[str, Any]] = []
    if mode in {"dense", "hybrid", "rerank"}:
        dense_hits = store.search_dense(
            course_id,
            embed_query(query),
            settings.dense_candidates,
            institution_id=institution_id,
        )
    if mode in {"bm25", "hybrid", "rerank"}:
        lexical_hits = search_bm25(
            course_id,
            query,
            settings.bm25_candidates,
            institution_id=institution_id,
        )
    if mode == "dense":
        ranked = dense_hits
    elif mode == "bm25":
        ranked = lexical_hits
    else:
        ranked = reciprocal_rank_fusion([dense_hits, lexical_hits])
        if mode == "rerank":
            ranked = maybe_flashrank(query, ranked, max(top_k, 6))
    return ranked[:top_k]


def _score_row(hit: dict[str, Any], query: str) -> dict[str, Any]:
    from app.rag.relevance import overlap_count

    return {
        "chunk_id": hit.get("chunk_id"),
        "source": hit.get("source"),
        "page": hit.get("page"),
        "course_id": hit.get("course_id"),
        "institution_id": hit.get("institution_id"),
        "dense_or_mode_score": hit.get("score"),
        "rrf_score": hit.get("rrf_score"),
        "rerank_score": hit.get("rerank_score"),
        "overlap": overlap_count(query, hit.get("text") or ""),
        "text": (hit.get("text") or "")[:280],
    }


def _relevant_rank(hits: list[dict[str, Any]], item: dict[str, Any]) -> int | None:
    if item.get("unsupported"):
        return None
    for rank, hit in enumerate(hits, start=1):
        if _contains_any(hit.get("text") or "", item.get("relevant_tokens") or []):
            return rank
    return None


def evaluate_set(name: str, queries: list[dict[str, Any]], *, top_k: int = TOP_K) -> dict[str, Any]:
    from app.rag.relevance import apply_abstention, overlap_count

    report: dict[str, Any] = {"name": name, "query_count": len(queries), "top_k": top_k, "modes": {}}
    for mode in MODES:
        rows = []
        unfiltered_supported_hits = 0
        filtered_supported_hits = 0
        supported = 0
        unsupported = 0
        unsupported_unfiltered_nonempty = 0
        unsupported_filtered_empty = 0
        for item in queries:
            started = time.perf_counter()
            unfiltered = rank_unfiltered(
                item["course_id"],
                item["query"],
                institution_id=item["institution_id"],
                top_k=top_k,
                mode=mode,
            )
            filtered = apply_abstention(item["query"], unfiltered)
            elapsed_ms = (time.perf_counter() - started) * 1000
            relevant_rank = _relevant_rank(unfiltered, item)
            if item.get("unsupported"):
                unsupported += 1
                unsupported_unfiltered_nonempty += int(bool(unfiltered))
                unsupported_filtered_empty += int(not filtered)
            else:
                supported += 1
                unfiltered_supported_hits += int(relevant_rank is not None)
                filtered_supported_hits += int(
                    any(_contains_any(hit.get("text") or "", item.get("relevant_tokens") or []) for hit in filtered)
                )
            top = unfiltered[0] if unfiltered else {}
            rows.append(
                {
                    "id": item["id"],
                    "query": item["query"],
                    "unsupported": bool(item.get("unsupported")),
                    "kind": item.get("kind"),
                    "latency_ms": round(elapsed_ms, 2),
                    "unfiltered_count": len(unfiltered),
                    "filtered_count": len(filtered),
                    "filtered_abstained": not filtered,
                    "relevant_rank_unfiltered": relevant_rank,
                    "top_overlap": overlap_count(item["query"], top.get("text") or "") if top else 0,
                    "top_dense_or_mode_score": top.get("score"),
                    "top_rrf_score": top.get("rrf_score"),
                    "top_rerank_score": top.get("rerank_score"),
                    "unfiltered": [_score_row(hit, item["query"]) for hit in unfiltered],
                }
            )
        report["modes"][mode] = {
            "supported_queries": supported,
            "unfiltered_supported_recall_at_k": (unfiltered_supported_hits / supported) if supported else None,
            "filtered_supported_recall_at_k": (filtered_supported_hits / supported) if supported else None,
            "unsupported_queries": unsupported,
            "unsupported_unfiltered_returned_chunks": unsupported_unfiltered_nonempty,
            "unsupported_filtered_abstained": unsupported_filtered_empty,
            "rows": rows,
        }
    return report


def score_summary(eval_report: dict[str, Any], mode: str) -> dict[str, Any]:
    supported = [row for row in eval_report["modes"][mode]["rows"] if not row["unsupported"] and row["unfiltered"]]
    unsupported = [row for row in eval_report["modes"][mode]["rows"] if row["unsupported"] and row["unfiltered"]]

    def collect(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
        values = [float(row[key]) for row in rows if row.get(key) is not None]
        if not values:
            return {"n": 0}
        return {
            "n": len(values),
            "min": min(values),
            "max": max(values),
            "mean": statistics.mean(values),
            "median": statistics.median(values),
        }

    return {
        "supported_top_dense_or_mode_score": collect(supported, "top_dense_or_mode_score"),
        "unsupported_top_dense_or_mode_score": collect(unsupported, "top_dense_or_mode_score"),
        "supported_top_rerank_score": collect(supported, "top_rerank_score"),
        "unsupported_top_rerank_score": collect(unsupported, "top_rerank_score"),
        "supported_top_overlap": collect(supported, "top_overlap"),
        "unsupported_top_overlap": collect(unsupported, "top_overlap"),
    }


def precision_recall_at_k(queries: list[dict[str, Any]], *, mode: str = "rerank") -> dict[str, Any]:
    from app.rag.relevance import apply_abstention
    from app.rag.store import get_store

    supported = [item for item in queries if not item.get("unsupported")]
    by_k: dict[str, Any] = {}
    inspections = []
    for k in range(1, 7):
        recalls = []
        precisions = []
        ceilings = []
        filtered_recalls = []
        filtered_precisions = []
        for item in supported:
            corpus = get_store().list_course_chunks(item["course_id"], institution_id=item["institution_id"])
            relevant_in_corpus = sum(
                1 for chunk in corpus if _contains_any(chunk.get("text") or "", item.get("relevant_tokens") or [])
            )
            ceiling = (min(k, relevant_in_corpus) / k) if k else 0.0
            ceilings.append(ceiling)
            unfiltered = rank_unfiltered(
                item["course_id"],
                item["query"],
                institution_id=item["institution_id"],
                top_k=k,
                mode=mode,
            )
            flags = [_contains_any(hit.get("text") or "", item.get("relevant_tokens") or []) for hit in unfiltered]
            recalls.append(1.0 if any(flags) else 0.0)
            precisions.append((sum(1 for flag in flags if flag) / len(unfiltered)) if unfiltered else 0.0)
            filtered = apply_abstention(item["query"], unfiltered)
            fflags = [_contains_any(hit.get("text") or "", item.get("relevant_tokens") or []) for hit in filtered]
            filtered_recalls.append(1.0 if any(fflags) else 0.0)
            filtered_precisions.append((sum(1 for flag in fflags if flag) / len(filtered)) if filtered else 0.0)
            if k == 5:
                unlabelled = []
                for hit in unfiltered:
                    labelled = _contains_any(hit.get("text") or "", item.get("relevant_tokens") or [])
                    if labelled:
                        continue
                    unlabelled.append(
                        {
                            "source": hit.get("source"),
                            "page": hit.get("page"),
                            "same_expected_source": hit.get("source") == item.get("expected_source"),
                            "text": (hit.get("text") or "")[:220],
                        }
                    )
                inspections.append(
                    {
                        "id": item["id"],
                        "query": item["query"],
                        "relevant_chunks_in_corpus": relevant_in_corpus,
                        "precision_ceiling_at_5": ceiling if k == 5 else (min(5, relevant_in_corpus) / 5),
                        "unlabelled_hits": unlabelled,
                    }
                )
        by_k[str(k)] = {
            "unfiltered_recall": sum(recalls) / len(recalls),
            "unfiltered_precision": sum(precisions) / len(precisions),
            "filtered_recall": sum(filtered_recalls) / len(filtered_recalls),
            "filtered_precision": sum(filtered_precisions) / len(filtered_precisions),
            "mean_precision_ceiling": sum(ceilings) / len(ceilings),
        }
    neighbour_same_source = 0
    neighbour_other_source = 0
    unlabelled_total = 0
    for row in inspections:
        for hit in row["unlabelled_hits"]:
            unlabelled_total += 1
            if hit["same_expected_source"]:
                neighbour_same_source += 1
            else:
                neighbour_other_source += 1
    return {
        "mode": mode,
        "supported_queries": len(supported),
        "by_k": by_k,
        "unlabelled_hit_inspection_at_5": {
            "unlabelled_total": unlabelled_total,
            "same_expected_source": neighbour_same_source,
            "other_source_same_course": neighbour_other_source,
            "rows": inspections,
        },
    }


def bm25_index_probe() -> dict[str, Any]:
    from app.rag.bm25_index import search_bm25, tokenize
    from app.rag.relevance import tokens_match
    from app.rag.store import get_store

    chunks = get_store().list_course_chunks("dsa-101", institution_id="northbridge")
    searching = [chunk for chunk in chunks if "DSA_SEARCH_P1" in (chunk.get("text") or "")]
    query_tokens = tokenize("index")
    doc_tokens = tokenize(searching[0]["text"]) if searching else []
    hits = search_bm25("dsa-101", "index", 5, institution_id="northbridge")
    return {
        "query_tokens": query_tokens,
        "searching_chunk_contains_indexes": any(token == "indexes" for token in doc_tokens),
        "searching_chunk_contains_index": any(token == "index" for token in doc_tokens),
        "exact_token_match": "index" in doc_tokens,
        "relevance_morphology_match": any(tokens_match("index", token) for token in doc_tokens),
        "bm25_hit_count": len(hits),
        "bm25_sources": [hit.get("source") for hit in hits],
        "bm25_scores": [hit.get("score") for hit in hits],
    }


def run_investigation() -> dict[str, Any]:
    from tests.p3.acceptance.catalog import (
        corrected_retrieval_queries,
        holdout_retrieval_queries,
        paraphrase_retrieval_queries,
        retrieval_queries,
    )
    from tests.p3.acceptance.generate import generate_all, write_ground_truth

    if not qdrant_ready():
        raise RuntimeError(f"Qdrant is not reachable at {QDRANT_URL}")

    write_ground_truth()
    files = generate_all()
    work = BACKEND_ROOT / "data" / "p3_acceptance_runtime"
    if work.exists():
        import shutil

        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    configure_runtime(work)
    reset_runtime()
    ingest_report = run_ingestion(files)
    ingest_report.pop("_papers_full", None)
    ingest_report.pop("_docs", None)

    original = evaluate_set("original_50", retrieval_queries())
    corrected = evaluate_set("corrected_50", corrected_retrieval_queries())
    holdout = evaluate_set("holdout_12", holdout_retrieval_queries())
    paraphrase = evaluate_set("paraphrase_20", paraphrase_retrieval_queries())
    precision = {
        "original_corrected_labels": precision_recall_at_k(corrected_retrieval_queries(), mode="rerank"),
        "paraphrase": precision_recall_at_k(paraphrase_retrieval_queries(), mode="rerank"),
    }
    payload = {
        "purpose": "D9 evaluation-only investigation with token-overlap filter disabled for candidate measurement",
        "filter_disabled_for_candidate_measurement": True,
        "production_filter_still_applied_for_comparison": True,
        "ingestion_token_hits": ingest_report.get("extraction_accuracy", {}).get("token_hits"),
        "original": original,
        "corrected": corrected,
        "holdout": holdout,
        "paraphrase": paraphrase,
        "score_summaries": {
            "paraphrase_rerank": score_summary(paraphrase, "rerank"),
            "paraphrase_dense": score_summary(paraphrase, "dense"),
            "original_rerank": score_summary(original, "rerank"),
            "holdout_rerank": score_summary(holdout, "rerank"),
            "corrected_rerank": score_summary(corrected, "rerank"),
        },
        "precision_recall_at_k": precision,
        "bm25_index_probe": bm25_index_probe(),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "investigation.json").write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    summary = {
        "paraphrase_unfiltered_vs_filtered": {
            mode: {
                "unfiltered_recall": paraphrase["modes"][mode]["unfiltered_supported_recall_at_k"],
                "filtered_recall": paraphrase["modes"][mode]["filtered_supported_recall_at_k"],
            }
            for mode in MODES
        },
        "paraphrase_relevant_ranks_rerank": [
            {"id": row["id"], "rank": row["relevant_rank_unfiltered"], "top_source": (row["unfiltered"][0]["source"] if row["unfiltered"] else None),
             "top_dense_or_mode_score": row["top_dense_or_mode_score"], "top_rerank_score": row["top_rerank_score"], "top_overlap": row["top_overlap"]}
            for row in paraphrase["modes"]["rerank"]["rows"]
        ],
        "score_summaries": payload["score_summaries"],
        "precision_original_corrected": precision["original_corrected_labels"]["by_k"],
        "bm25_index_probe": payload["bm25_index_probe"],
        "results": str(RESULTS_DIR / "investigation.json"),
    }
    (RESULTS_DIR / "investigation_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run_investigation(), indent=2, default=str))
