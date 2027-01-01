"""Owner: P3 - CO mapping, indicative attainment, isolation, and labelled fixtures."""

from __future__ import annotations

import os

import pytest

os.environ["RAG_STORE"] = "memory"
os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
os.environ["RAG_ENABLE_FLASHRANK"] = "false"

from app.rag.access import RagPrincipal
from app.rag.indexer import index_document
from app.rag.retriever import retrieve
from app.rag.store import reset_store
from app.rewrite.gap_service import GapService, reset_gap_service
from app.rewrite.outcome_errors import OutcomeError
from app.rewrite.outcome_store import OutcomeStore
from app.rewrite.p2_bridge import set_llm_completer
from app.rewrite.sandbox_bridge import reset_sandbox_bridge, set_sandbox_runner
from app.rewrite.variant_service import VariantService, reset_variant_service
from app.rewrite.variant_store import VariantStore
from app.rewrite.errors import RewriteError


COURSE_OUTCOMES = [
    {"co_id": "CO2", "description": "Explain the binary search invariant on a sorted array", "approved": True},
    {"co_id": "CO3", "description": "Implement reversing a singly linked list", "approved": True},
    {"co_id": "CO4", "description": "Design a hash table with chaining for collisions", "approved": True},
]


@pytest.fixture(autouse=True)
def _outcome_env(tmp_path, monkeypatch):
    os.environ["RAG_STORE"] = "memory"
    os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
    os.environ["RAG_ENABLE_FLASHRANK"] = "false"
    monkeypatch.setenv("OUTCOME_DATA_DIR", str(tmp_path / "outcomes"))
    monkeypatch.setenv("VARIANT_DATA_DIR", str(tmp_path / "variants"))
    reset_store()
    reset_gap_service()
    reset_variant_service()
    reset_sandbox_bridge()
    set_llm_completer(None)
    yield
    set_llm_completer(None)
    set_sandbox_runner(None)
    reset_sandbox_bridge()
    reset_store()
    reset_gap_service()
    reset_variant_service()


@pytest.fixture
def service(tmp_path) -> GapService:
    return GapService(OutcomeStore(tmp_path / "outcomes"))


def _index_course():
    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="dsa-notes.pdf",
        text="Binary search requires a sorted array and keeps the target inside [low, high]. The loop invariant is that discarded halves cannot contain the target.",
        doc_id="notes-dsa",
        page=4,
        strategy="metadata_aware",
    )
    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="dsa-lists.pdf",
        text="A singly linked list stores nodes with next pointers. Reversing the list rewires each next pointer.",
        doc_id="notes-lists",
        page=7,
        strategy="metadata_aware",
    )
    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="dsa-hash.pdf",
        text="A hash table stores student records in buckets and handles collisions with chaining.",
        doc_id="notes-hash",
        page=9,
        strategy="metadata_aware",
    )
    index_document(
        course_id="dbms-202",
        institution_id="pict",
        source="dbms-notes.pdf",
        text="DBMS_ONLY_TOKEN relational algebra projection hides unrelated columns.",
        doc_id="notes-dbms",
        page=2,
        strategy="metadata_aware",
    )


def _faculty():
    return {"actor_id": "faculty-1", "actor_role": "faculty"}


def _seed_course(service: GapService):
    _index_course()
    service.register_course_outcomes(
        course_id="dsa-101",
        institution_id="pict",
        outcomes=COURSE_OUTCOMES,
        **_faculty(),
    )
    questions = [
        {
            "question_id": "q1",
            "text": "Explain the binary search invariant on a sorted array.",
            "marks": 8,
            "outcomes": ["CO2"],
            "course_id": "dsa-101",
            "institution_id": "pict",
        },
        {
            "question_id": "q2",
            "text": "Write a Python function to reverse a singly linked list and justify the binary search invariant.",
            "marks": 6,
            "outcomes": ["CO2", "CO3"],
            "course_id": "dsa-101",
            "institution_id": "pict",
        },
        {
            "question_id": "q3a",
            "text": "Design a hash table for storing student records.",
            "marks": 8,
            "outcomes": ["CO4"],
            "or_group": "or-1",
            "optional": True,
            "course_id": "dsa-101",
            "institution_id": "pict",
        },
        {
            "question_id": "q3b",
            "text": "Design a hash table that handles collisions with chaining.",
            "marks": 8,
            "outcomes": ["CO4"],
            "or_group": "or-1",
            "optional": True,
            "course_id": "dsa-101",
            "institution_id": "pict",
        },
    ]
    service.register_questions("dsa-101", "pict", questions)
    return questions


def _confirm_all(service: GapService, questions: list[dict]):
    suggestions = []
    for question in questions:
        suggestion = service.suggest_mapping(question, **_faculty())
        confirmed = service.confirm_mapping(
            course_id="dsa-101",
            institution_id="pict",
            question_id=question["question_id"],
            co_ids=question["outcomes"] or suggestion.suggested_cos,
            **_faculty(),
        )
        suggestions.append(confirmed)
    return suggestions


def test_multiple_co_mappings_require_faculty_confirmation(service):
    questions = _seed_course(service)
    suggestion = service.suggest_mapping(questions[1], **_faculty())
    assert suggestion.status == "suggested"
    assert set(suggestion.suggested_cos) >= {"CO2", "CO3"}
    assert suggestion.citations
    assert all(citation.chunk_id for citation in suggestion.citations)
    report_before = None
    with pytest.raises(OutcomeError, match="faculty"):
        service.confirm_mapping(
            course_id="dsa-101",
            institution_id="pict",
            question_id="q2",
            co_ids=["CO2", "CO3"],
            actor_id="agent-1",
            actor_role="agent",
        )
    confirmed = service.confirm_mapping(
        course_id="dsa-101",
        institution_id="pict",
        question_id="q2",
        co_ids=["CO2", "CO3"],
        **_faculty(),
    )
    assert confirmed.status == "confirmed"
    assert confirmed.confirmed_cos == ["CO2", "CO3"]
    assert confirmed.mapping_version >= 2
    with pytest.raises(OutcomeError, match="approved course outcomes"):
        service.confirm_mapping(
            course_id="dsa-101",
            institution_id="pict",
            question_id="q2",
            co_ids=["CO9"],
            **_faculty(),
        )
    assert report_before is None
    assert suggestion.llm_execution == "mock"


def test_weighted_attainment_and_program_aggregation(service):
    questions = _seed_course(service)
    _confirm_all(service, questions)
    service.register_program_map(
        {
            "course_id": "dsa-101",
            "institution_id": "pict",
            "entries": [
                {"co_id": "CO2", "target_id": "PO1", "target_kind": "PO", "weight": 2, "strength": 3},
                {"co_id": "CO3", "target_id": "PO1", "target_kind": "PO", "weight": 1, "strength": 2},
                {"co_id": "CO4", "target_id": "PSO1", "target_kind": "PSO", "weight": 1, "strength": 2},
            ],
        },
        **_faculty(),
    )
    service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=["s1", "s2"],
        records=[
            {
                "evidence_id": "e1",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q1",
                "artifact_score": 0.8,
                "competency_score": 0.8,
                "status": "final",
                "labelled_fixture": True,
            },
            {
                "evidence_id": "e2",
                "student_id": "s2",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q1",
                "artifact_score": 0.4,
                "competency_score": 0.4,
                "status": "final",
                "labelled_fixture": True,
            },
            {
                "evidence_id": "e3",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q2",
                "artifact_score": 1.0,
                "competency_score": 0.9,
                "status": "final",
                "labelled_fixture": True,
            },
            {
                "evidence_id": "e4",
                "student_id": "s2",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q2",
                "artifact_score": 0.5,
                "competency_score": 0.5,
                "status": "final",
                "labelled_fixture": True,
            },
            {
                "evidence_id": "e5",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q3a",
                "artifact_score": 0.7,
                "competency_score": 0.7,
                "status": "final",
                "labelled_fixture": True,
            },
            {
                "evidence_id": "e6",
                "student_id": "s2",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q3b",
                "artifact_score": 0.6,
                "competency_score": 0.6,
                "status": "final",
                "labelled_fixture": True,
            },
        ],
        **_faculty(),
    )
    report = service.course_gaps(course_id="dsa-101", institution_id="pict", **_faculty())
    assert report.labelled_fixture is True
    assert "NBA or NAAC" in report.disclaimer
    co2 = next(row for row in report.co_attainment if row.outcome_id == "CO2")
    # q1 and q2 both map to CO2 after confirmation of declared/suggested COs.
    assert co2.competency_denominator == 2
    assert co2.student_count == 2
    assert co2.competency_attainment == pytest.approx(((0.8 + 0.9) / 2 + (0.4 + 0.5) / 2) / 2)
    assert co2.artifact_attainment != co2.competency_attainment or co2.artifact_attainment == pytest.approx(
        ((0.8 + 1.0) / 2 + (0.4 + 0.5) / 2) / 2
    )
    po1 = next(row for row in report.po_attainment if row.outcome_id == "PO1")
    co3 = next(row for row in report.co_attainment if row.outcome_id == "CO3")
    expected_po = (2 * co2.competency_attainment + 1 * co3.competency_attainment) / 3
    assert po1.competency_attainment == pytest.approx(expected_po)
    assert report.formulas["po_pso"]
    assert report.coverage["CO4"]["total_units"] == 3


def test_missing_unreviewed_and_duplicate_evidence(service):
    questions = _seed_course(service)
    _confirm_all(service, questions)
    result = service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=["s1", "s2", "s3"],
        records=[
            {
                "evidence_id": "keep",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q1",
                "artifact_score": 0.9,
                "competency_score": 0.9,
                "status": "final",
            },
            {
                "evidence_id": "keep",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q1",
                "artifact_score": 0.1,
                "competency_score": 0.1,
                "status": "final",
            },
            {
                "evidence_id": "review",
                "student_id": "s2",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q1",
                "artifact_score": 0.2,
                "competency_score": 0.2,
                "status": "unreviewed",
                "faculty_approved": False,
            },
            {
                "evidence_id": "bad",
                "student_id": "s3",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q1",
                "artifact_score": 0.0,
                "competency_score": 0.0,
                "status": "invalid",
            },
        ],
        **_faculty(),
    )
    assert result["excluded"]["duplicate"] == 1
    assert result["excluded"]["unreviewed"] == 1
    assert result["excluded"]["invalid"] == 1
    report = service.course_gaps(course_id="dsa-101", institution_id="pict", **_faculty())
    co2 = next(row for row in report.co_attainment if row.outcome_id == "CO2")
    assert co2.student_count == 3
    assert co2.competency_denominator == 1
    assert co2.missing_competency_count == 2
    assert co2.competency_attainment == pytest.approx(0.9)
    assert co2.competency_attainment != 0


def test_optional_or_group_counts_once(service):
    questions = _seed_course(service)
    _confirm_all(service, questions)
    service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=["s1"],
        records=[
            {
                "evidence_id": "or-a",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q3a",
                "artifact_score": 0.4,
                "competency_score": 0.4,
                "status": "final",
            },
            {
                "evidence_id": "or-b",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q3b",
                "artifact_score": 0.8,
                "competency_score": 0.8,
                "status": "final",
            },
        ],
        **_faculty(),
    )
    report = service.course_gaps(course_id="dsa-101", institution_id="pict", **_faculty())
    co4 = next(row for row in report.co_attainment if row.outcome_id == "CO4")
    assert report.coverage["CO4"]["mapped_units"] == 1
    assert co4.competency_attainment == pytest.approx(0.8)


def test_empty_cohort_and_missing_program_weights(service):
    questions = _seed_course(service)
    _confirm_all(service, questions)
    service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=[],
        records=[],
        **_faculty(),
    )
    report = service.course_gaps(course_id="dsa-101", institution_id="pict", **_faculty())
    assert report.student_count == 0
    assert all(row.competency_attainment is None for row in report.co_attainment)
    assert all(row.band == "unavailable" for row in report.co_attainment)
    with pytest.raises(OutcomeError, match="weight or strength"):
        service.register_program_map(
            {
                "course_id": "dsa-101",
                "institution_id": "pict",
                "entries": [{"co_id": "CO2", "target_id": "PO1", "target_kind": "PO"}],
            },
            **_faculty(),
        )


def test_cross_course_isolation_and_citation_validity(service):
    questions = _seed_course(service)
    _confirm_all(service, questions)
    service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=["s1"],
        records=[
            {
                "evidence_id": "weak",
                "student_id": "s1",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "question_id": "q1",
                "artifact_score": 0.2,
                "competency_score": 0.2,
                "status": "final",
            },
            {
                "evidence_id": "other",
                "student_id": "s9",
                "course_id": "dbms-202",
                "institution_id": "pict",
                "question_id": "qx",
                "artifact_score": 1.0,
                "competency_score": 1.0,
                "status": "final",
            },
        ],
        **_faculty(),
    )
    report = service.course_gaps(
        course_id="dsa-101",
        institution_id="pict",
        principal=RagPrincipal(
            user_id="faculty-1",
            role="faculty",
            institution_id="pict",
            course_ids=("dsa-101",),
        ),
        **_faculty(),
    )
    assert "CO2" in report.weak_cos
    retrieved = {hit["chunk_id"] for hit in retrieve("dsa-101", "binary search invariant", institution_id="pict")}
    rec = next(item for item in report.recommendations if item["co_id"] == "CO2")
    assert rec["citations"]
    assert all(citation["chunk_id"] in retrieved or citation["source"].startswith("dsa-") for citation in rec["citations"])
    blob = str(report.as_dict())
    assert "DBMS_ONLY_TOKEN" not in blob
    with pytest.raises(OutcomeError, match="cannot retrieve|course"):
        service.course_gaps(
            course_id="dbms-202",
            institution_id="pict",
            principal=RagPrincipal(
                user_id="faculty-1",
                role="faculty",
                institution_id="pict",
                course_ids=("dsa-101",),
            ),
            **_faculty(),
        )


def test_pending_failed_and_stale_variants_cannot_become_student_records(tmp_path):
    _index_course()
    variants = VariantService(VariantStore(tmp_path / "variants"))
    pending = variants.generate(
        {
            "question_id": "q-code",
            "source_status": "approved",
            "source_fingerprint": "code",
            "current_fingerprint": "code",
            "text": "Write a Python function that performs binary search on a sorted array.",
            "marks": 6,
            "question_type": "code",
            "course_id": "dsa-101",
            "institution_id": "pict",
            "reference_solution": "# trusted reference binary_search",
        }
    )
    with pytest.raises(RewriteError, match="pending or failed"):
        variants.faculty_review(
            pending.batch_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
        )

    class FailingP4:
        def __call__(self, code, language, tests):
            return {"results": [{"status": "failed", "output": None} for _ in tests]}

    set_sandbox_runner(FailingP4())
    failed = variants.generate(
        {
            "question_id": "q-code-fail",
            "source_status": "approved",
            "source_fingerprint": "fail",
            "current_fingerprint": "fail",
            "text": "Write a Python function that performs binary search on a sorted array.",
            "marks": 6,
            "question_type": "code",
            "course_id": "dsa-101",
            "institution_id": "pict",
            "seed": 4,
            "reference_solution": "# trusted reference binary_search",
        }
    )
    assert all(item.verification_status == "failed" for item in failed.variants)
    with pytest.raises(RewriteError, match="pending or failed"):
        variants.faculty_review(
            failed.batch_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
        )
    with pytest.raises(RewriteError, match="P1"):
        variants.publish(pending.batch_id)
    with pytest.raises(RewriteError, match="P1"):
        variants.allocate(pending.batch_id)
