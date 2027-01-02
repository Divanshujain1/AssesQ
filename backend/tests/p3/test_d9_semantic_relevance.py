"""Owner: P3 - D9 regressions for semantic-aware relevance and BM25 morphology."""

from __future__ import annotations

import os
import urllib.request

import pytest

from app.rag.bm25_index import search_bm25, tokenize
from app.rag.embeddings import reset_embedding_cache
from app.rag.indexer import index_document
from app.rag.relevance import apply_abstention, overlap_count
from app.rag.retriever import retrieve
from app.rag.store import reset_store

QDRANT_URL = os.environ.get("QDRANT_URL", "http://127.0.0.1:6333")


def _qdrant_ready() -> bool:
    try:
        with urllib.request.urlopen(f"{QDRANT_URL}/readyz", timeout=2) as response:
            return response.status == 200
    except Exception:
        return False


@pytest.fixture
def hash_memory(monkeypatch):
    monkeypatch.setenv("RAG_STORE", "memory")
    monkeypatch.setenv("RAG_EMBEDDING_BACKEND", "hash")
    monkeypatch.setenv("RAG_ENABLE_FLASHRANK", "false")
    reset_embedding_cache()
    reset_store()
    yield
    reset_store()
    reset_embedding_cache()


def _index_search_notes():
    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="dsa-notes.pdf",
        text="Binary search requires a sorted array and keeps the target inside [low, high] indexes.",
        doc_id="notes-dsa",
        page=4,
        strategy="metadata_aware",
    )


def test_hash_backend_keeps_overlap_and_abstains_without_it(hash_memory):
    _index_search_notes()
    supported = retrieve("dsa-101", "binary search indexes", institution_id="pict")
    assert supported
    assert retrieve("dsa-101", "photosynthesis chloroplast stomata", institution_id="pict") == []


def test_catalogue_probes_still_require_lexical_overlap(hash_memory):
    _index_search_notes()
    assert retrieve("dsa-101", "ANSWER KEY TOKEN", institution_id="pict") == []
    assert retrieve("dsa-101", "DSA_UNKNOWN_PROBE_TOKEN", institution_id="pict") == []
    hits = [{"chunk_id": "c1", "text": "Binary search uses high indexes.", "source": "n.pdf", "page": 1}]
    assert apply_abstention("ANSWER KEY TOKEN", hits) == []


def test_bm25_matches_index_to_indexes(hash_memory):
    _index_search_notes()
    assert "index" in tokenize("indexes")
    hits = search_bm25("dsa-101", "index", 5, institution_id="pict")
    assert hits
    assert any("indexes" in (hit.get("text") or "") for hit in hits)
    retrieved = retrieve("dsa-101", "index", institution_id="pict")
    assert retrieved
    assert overlap_count("index", retrieved[0]["text"]) >= 1


@pytest.mark.skipif(not _qdrant_ready(), reason="Qdrant is not reachable on QDRANT_URL")
def test_bge_semantic_paraphrase_is_kept_and_unsupported_query_abstains(monkeypatch, tmp_path):
    monkeypatch.setenv("RAG_STORE", "qdrant")
    monkeypatch.setenv("QDRANT_URL", QDRANT_URL)
    monkeypatch.setenv("QDRANT_COLLECTION", "assessiq_d9_test")
    monkeypatch.setenv("RAG_EMBEDDING_BACKEND", "bge")
    monkeypatch.setenv("RAG_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    monkeypatch.setenv("RAG_ENABLE_FLASHRANK", "true")
    monkeypatch.setenv("RAG_INDEX_STAMP", str(tmp_path / "index_stamp.json"))
    reset_embedding_cache()
    reset_store()
    try:
        index_document(
            course_id="dsa-101",
            institution_id="pict",
            source="dsa-searching.pdf",
            text=(
                "UNIT 2 SEARCHING. DSA_SEARCH_P1 binary search requires a sorted array "
                "and keeps the target inside low and high. If the target is smaller than "
                "the middle value, discard the right half."
            ),
            doc_id="d9-search",
            page=1,
            strategy="metadata_aware",
        )
        paraphrase = "How can a hunt stay valid on a ranked collection after a leftover span is dropped?"
        assert overlap_count(
            paraphrase,
            "UNIT 2 SEARCHING. DSA_SEARCH_P1 binary search requires a sorted array "
            "and keeps the target inside low and high. If the target is smaller than "
            "the middle value, discard the right half.",
        ) == 0
        hits = retrieve("dsa-101", paraphrase, institution_id="pict")
        assert hits
        assert any("DSA_SEARCH_P1" in hit["text"] for hit in hits)
        assert retrieve("dsa-101", "medieval tapestry weaving guilds", institution_id="pict") == []
        assert retrieve("dsa-101", "DSA_UNKNOWN_PROBE_TOKEN", institution_id="pict") == []
        assert retrieve("dsa-101", "ANSWER KEY TOKEN", institution_id="pict") == []
    finally:
        reset_store()
        reset_embedding_cache()
