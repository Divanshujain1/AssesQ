"""Owner: P3 - Phase 1 integration: BGE vectors, Qdrant persistence, hybrid retrieval."""

from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

import pytest

from app.rag.embeddings import embed_query, embed_texts, embedding_identity, reset_embedding_cache
from app.rag.indexer import index_document
from app.rag.retriever import retrieve, retrieve_ranked
from app.rag.rrf_rerank import reciprocal_rank_fusion
from app.rag.store import disconnect_store, get_store, reset_store

QDRANT_URL = os.environ.get("QDRANT_URL", "http://127.0.0.1:6333")
CORPUS_PATH = Path(__file__).parent / "fixtures" / "academic_corpus.json"
RESULTS_PATH = Path(__file__).parent / "results" / "phase1_retrieval_eval.json"


def _qdrant_ready() -> bool:
    try:
        with urllib.request.urlopen(f"{QDRANT_URL}/readyz", timeout=2) as response:
            return response.status == 200
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _qdrant_ready(),
    reason="Qdrant is not reachable on QDRANT_URL",
)


@pytest.fixture(autouse=True)
def _qdrant_bge_env(tmp_path):
    os.environ["RAG_STORE"] = "qdrant"
    os.environ["QDRANT_URL"] = QDRANT_URL
    os.environ["RAG_EMBEDDING_BACKEND"] = "bge"
    os.environ["RAG_EMBEDDING_MODEL"] = "BAAI/bge-small-en-v1.5"
    os.environ["RAG_ENABLE_FLASHRANK"] = "true"
    os.environ["RAG_INDEX_STAMP"] = str(tmp_path / "index_stamp.json")
    os.environ["QDRANT_COLLECTION"] = "assessiq_phase1_test"
    reset_embedding_cache()
    reset_store()
    yield
    reset_store()
    reset_embedding_cache()


def _load_corpus() -> dict:
    return json.loads(CORPUS_PATH.read_text(encoding="utf-8"))


def _index_corpus() -> None:
    corpus = _load_corpus()
    for doc in corpus["documents"]:
        index_document(
            course_id=doc["course_id"],
            institution_id=corpus["institution_id"],
            source=doc["source"],
            text=doc["text"],
            doc_id=doc["doc_id"],
            page=doc["page"],
            doc_kind=doc["doc_kind"],
            strategy="structure_aware",
            reindex=True,
        )


def test_bge_small_returns_384_dimensional_vectors():
    identity = embedding_identity()
    assert identity["backend"] == "bge"
    assert identity["model"] == "BAAI/bge-small-en-v1.5"
    vectors = embed_texts(["Binary search requires a sorted array."])
    query = embed_query("sorted array search")
    assert len(vectors[0]) == 384
    assert len(query) == 384


def test_qdrant_index_retrieve_reindex_and_isolation():
    _index_corpus()
    hits = retrieve("dsa-101", "binary search loop invariant", institution_id="pict")
    assert hits
    assert set(hits[0]) == {"chunk_id", "text", "source", "page"}
    assert all("Boyce-Codd" not in hit["text"] for hit in hits)
    assert 1 <= len(hits) <= 6

    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="dsa-unit2-searching.pdf",
        text="Updated note: binary search loop invariant remains inside low and high.",
        doc_id="dsa-notes-u2",
        page=4,
        strategy="metadata_aware",
        reindex=True,
    )
    updated = retrieve("dsa-101", "loop invariant low and high", institution_id="pict")
    assert any("Updated note" in hit["text"] for hit in updated)

    leaked = retrieve("dbms-202", "binary search loop invariant", institution_id="pict")
    assert all(hit["source"].startswith("dbms-") for hit in leaked)


def test_qdrant_persists_after_store_reconnect():
    _index_corpus()
    first = retrieve("os-203", "round robin quantum", institution_id="pict")
    assert first
    disconnect_store()
    os.environ["RAG_STORE"] = "qdrant"
    os.environ["QDRANT_URL"] = QDRANT_URL
    os.environ["QDRANT_COLLECTION"] = "assessiq_phase1_test"
    second = retrieve("os-203", "round robin quantum", institution_id="pict")
    assert second
    assert second[0]["source"] == first[0]["source"]
    store = get_store()
    assert store.list_course_chunks("os-203", institution_id="pict")


def test_rrf_prefers_chunks_ranked_by_both_lists():
    fused = reciprocal_rank_fusion(
        [
            [{"chunk_id": "a", "score": 0.9}, {"chunk_id": "b", "score": 0.8}],
            [{"chunk_id": "b", "score": 3.0}, {"chunk_id": "c", "score": 2.0}],
        ]
    )
    assert fused[0]["chunk_id"] == "b"


def test_phase1_retrieval_evaluation_records_real_metrics():
    _index_corpus()
    corpus = _load_corpus()
    modes = ("dense", "bm25", "hybrid", "rerank")
    report = {
        "embedding": embedding_identity(),
        "qdrant_url": QDRANT_URL,
        "collection": os.environ["QDRANT_COLLECTION"],
        "modes": {},
    }

    for mode in modes:
        rows = []
        latencies = []
        source_hits = 0
        citation_hits = 0
        leak_count = 0
        for item in corpus["queries"]:
            started = time.perf_counter()
            ranked = retrieve_ranked(
                item["course_id"],
                item["query"],
                institution_id=corpus["institution_id"],
                top_k=5,
                mode=mode,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            latencies.append(elapsed_ms)
            sources = [hit.get("source") for hit in ranked]
            pages = [hit.get("page") for hit in ranked]
            source_ok = item["expected_source"] in sources
            citation_ok = any(
                hit.get("source") == item["expected_source"]
                and hit.get("page") == item["expected_page"]
                for hit in ranked
            )
            leaked = any(
                hit.get("course_id") not in {None, item["course_id"]}
                for hit in ranked
            )
            source_hits += int(source_ok)
            citation_hits += int(citation_ok)
            leak_count += int(leaked)
            rows.append(
                {
                    "id": item["id"],
                    "query": item["query"],
                    "latency_ms": round(elapsed_ms, 2),
                    "returned": [
                        {
                            "chunk_id": hit.get("chunk_id"),
                            "source": hit.get("source"),
                            "page": hit.get("page"),
                            "text": hit.get("text"),
                        }
                        for hit in ranked
                    ],
                    "source_hit": source_ok,
                    "citation_hit": citation_ok,
                    "leaked": leaked,
                }
            )
        latencies_sorted = sorted(latencies)
        p50 = latencies_sorted[len(latencies_sorted) // 2]
        report["modes"][mode] = {
            "queries": len(corpus["queries"]),
            "source_recall": source_hits / len(corpus["queries"]),
            "citation_accuracy": citation_hits / len(corpus["queries"]),
            "cross_course_leaks": leak_count,
            "latency_ms": {
                "p50": round(p50, 2),
                "max": round(max(latencies), 2),
                "mean": round(sum(latencies) / len(latencies), 2),
            },
            "rows": rows,
        }

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    reranked = report["modes"]["rerank"]
    assert reranked["cross_course_leaks"] == 0
    assert reranked["source_recall"] >= 0.6
    public = retrieve(
        "dsa-101",
        "binary search loop invariant",
        institution_id="pict",
    )
    assert public
    assert set(public[0]) == {"chunk_id", "text", "source", "page"}
