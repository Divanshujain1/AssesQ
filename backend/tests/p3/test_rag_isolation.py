"""Owner: P3 - Ensures retrieval never leaks another course or answer keys."""

from __future__ import annotations

import os

import pytest

os.environ["RAG_STORE"] = "memory"
os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
os.environ["RAG_ENABLE_FLASHRANK"] = "false"

from app.rag.access import RagPrincipal
from app.rag.chunker import chunk_course_document
from app.rag.embeddings import embed_query, embed_texts, hash_backend_allowed
from app.rag.index_stamp import assert_compatible_index, write_stamp
from app.rag.indexer import index_document
from app.rag.retriever import retrieve, retrieve_authorized, retrieve_ranked
from app.rag.store import get_store, reset_store


@pytest.fixture(autouse=True)
def _fresh_store():
    os.environ["RAG_STORE"] = "memory"
    os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
    os.environ["RAG_ENABLE_FLASHRANK"] = "false"
    reset_store()
    yield
    reset_store()


def _index(
    course_id: str,
    text: str,
    doc_id: str,
    source: str,
    page: int = 1,
    institution_id: str = "pict",
    doc_kind: str = "course_material",
):
    return index_document(
        course_id=course_id,
        institution_id=institution_id,
        source=source,
        text=text,
        doc_id=doc_id,
        page=page,
        doc_kind=doc_kind,
        strategy="metadata_aware",
    )


def test_chunker_keeps_course_metadata():
    chunks = chunk_course_document(
        {
            "text": "Binary search needs a monotonic predicate.",
            "doc_id": "notes-1",
            "institution_id": "pict",
            "course_id": "dsa-101",
            "source": "unit2-notes.pdf",
            "page": 4,
        },
        strategy="metadata_aware",
    )
    assert chunks
    meta = chunks[0]["metadata"]
    assert meta["course_id"] == "dsa-101"
    assert meta["source"] == "unit2-notes.pdf"
    assert meta["page"] == 4
    assert meta["is_answer_key"] is False


def test_hash_embeddings_are_384_dimensional():
    assert hash_backend_allowed()
    vectors = embed_texts(["binary search invariant"])
    query = embed_query("binary search invariant")
    assert len(vectors[0]) == 384
    assert len(query) == 384


def test_retrieve_returns_contract_fields_for_the_same_course():
    _index(
        "dsa-101",
        "A monotonic API lets binary search find the first failed build.",
        "notes-1",
        "unit2-notes.pdf",
        page=7,
    )
    hits = retrieve("dsa-101", "first failed build monotonic")
    assert hits
    assert set(hits[0]) == {"chunk_id", "text", "source", "page"}
    assert hits[0]["source"] == "unit2-notes.pdf"
    assert hits[0]["page"] == 7
    assert "failed build" in hits[0]["text"]


def test_retrieve_never_returns_another_course():
    _index(
        "dsa-101",
        "Course A secret lecture: first failed build using binary search.",
        "a-notes",
        "course-a.pdf",
    )
    _index(
        "dbms-202",
        "Course B secret lecture: first failed build using binary search.",
        "b-notes",
        "course-b.pdf",
    )
    hits = retrieve("dsa-101", "first failed build binary search")
    assert hits
    assert all(hit["source"] == "course-a.pdf" for hit in hits)
    assert all("Course B" not in hit["text"] for hit in hits)


def test_dense_and_bm25_paths_are_course_scoped():
    _index("dsa-101", "binary search invariant stays inside low high", "a1", "a.pdf")
    _index("dbms-202", "binary search invariant stays inside low high", "b1", "b.pdf")
    dense = retrieve_ranked("dsa-101", "binary search invariant", mode="dense")
    lexical = retrieve_ranked("dsa-101", "binary search invariant", mode="bm25")
    hybrid = retrieve_ranked("dsa-101", "binary search invariant", mode="hybrid")
    for hits in (dense, lexical, hybrid):
        assert hits
        assert all(hit["source"] == "a.pdf" for hit in hits)


def test_institution_filter_blocks_same_course_id_from_another_campus():
    _index(
        "dsa-101",
        "PICT notes: round robin quantum scheduling",
        "pict-os",
        "pict-os.pdf",
        institution_id="pict",
    )
    _index(
        "dsa-101",
        "OTHER notes: round robin quantum scheduling",
        "other-os",
        "other-os.pdf",
        institution_id="other-college",
    )
    hits = retrieve(
        "dsa-101",
        "round robin quantum",
        institution_id="pict",
    )
    assert hits
    assert all(hit["source"] == "pict-os.pdf" for hit in hits)
    assert all("OTHER" not in hit["text"] for hit in hits)


def test_answer_keys_are_rejected_before_index():
    with pytest.raises(ValueError, match="never be indexed"):
        index_document(
            course_id="dsa-101",
            institution_id="pict",
            source="key.pdf",
            text="Correct answer: return mid when nums[mid] == target.",
            doc_id="key-1",
            doc_kind="answer_key",
        )
    assert retrieve("dsa-101", "return mid") == []


def test_hidden_tests_are_rejected_before_index():
    with pytest.raises(ValueError, match="never be indexed"):
        index_document(
            course_id="dsa-101",
            institution_id="pict",
            source="hidden.json",
            text="Hidden test: empty array must return -1.",
            doc_id="ht-1",
            doc_kind="hidden_tests",
        )
    store = get_store()
    assert store.list_course_chunks("dsa-101") == []


def test_unauthorized_principal_cannot_retrieve_by_guessing_course_id():
    _index("dsa-101", "secret DSA lecture on binary search", "a1", "a.pdf")
    outsider = RagPrincipal(
        user_id="student-9",
        role="student",
        institution_id="pict",
        course_ids=("dbms-202",),
    )
    with pytest.raises(PermissionError, match="cannot retrieve"):
        retrieve_authorized(outsider, "dsa-101", "binary search")


def test_enrolled_principal_can_retrieve_own_course():
    _index("dsa-101", "secret DSA lecture on binary search", "a1", "a.pdf")
    student = RagPrincipal(
        user_id="student-1",
        role="student",
        institution_id="pict",
        course_ids=("dsa-101",),
    )
    hits = retrieve_authorized(student, "dsa-101", "binary search")
    assert hits
    assert hits[0]["source"] == "a.pdf"


def test_reindex_replaces_previous_document_text():
    _index("dsa-101", "old wording about linear search only", "notes-1", "notes.pdf")
    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="notes.pdf",
        text="new wording about binary search invariant",
        doc_id="notes-1",
        page=2,
        strategy="metadata_aware",
        reindex=True,
    )
    hits = retrieve("dsa-101", "binary search invariant")
    assert hits
    assert "new wording" in hits[0]["text"]
    assert all("old wording" not in hit["text"] for hit in hits)


def test_mixed_embedding_models_are_rejected():
    _index("dsa-101", "binary search notes", "n1", "n.pdf")
    write_stamp({"backend": "bge", "model": "BAAI/bge-small-en-v1.5", "vector_size": 384})
    with pytest.raises(RuntimeError, match="mix embedding models"):
        assert_compatible_index()
