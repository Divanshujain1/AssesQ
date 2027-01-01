"""Owner: P3 - Regression tests for audit defects remediated in Phase 7."""

from __future__ import annotations

import math
import os
from pathlib import Path

import pytest

os.environ["RAG_STORE"] = "memory"
os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
os.environ["RAG_ENABLE_FLASHRANK"] = "false"

from app.ingest.errors import IngestError
from app.rag.indexer import index_document
from app.rag.retriever import retrieve, retrieve_authorized, retrieve_ranked
from app.rag.store import reset_store
from app.rag.access import RagPrincipal
from app.rewrite.errors import RewriteError
from app.rewrite.gap_service import GapService, reset_gap_service
from app.rewrite.outcome_errors import OutcomeError
from app.rewrite.outcome_store import OutcomeStore
from app.rewrite.service import get_rewrite_service, reset_rewrite_service
from app.rewrite.variant_service import get_variant_service, reset_variant_service

ROOT = Path(__file__).resolve().parents[2]
MODES = ("dense", "bm25", "hybrid", "rerank")


@pytest.fixture(autouse=True)
def _phase7_env(tmp_path, monkeypatch):
    os.environ["RAG_STORE"] = "memory"
    os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
    os.environ["RAG_ENABLE_FLASHRANK"] = "false"
    monkeypatch.setenv("REWRITE_DATA_DIR", str(tmp_path / "rewrite"))
    monkeypatch.setenv("VARIANT_DATA_DIR", str(tmp_path / "variants"))
    monkeypatch.setenv("OUTCOME_DATA_DIR", str(tmp_path / "outcomes"))
    reset_store()
    reset_rewrite_service()
    reset_variant_service()
    reset_gap_service()
    yield
    reset_store()
    reset_rewrite_service()
    reset_variant_service()
    reset_gap_service()


def _index(
    text: str,
    *,
    doc_id: str,
    source: str,
    institution_id: str = "pict",
    course_id: str = "dsa-101",
):
    return index_document(
        course_id=course_id,
        institution_id=institution_id,
        source=source,
        text=text,
        doc_id=doc_id,
        page=1,
        strategy="metadata_aware",
    )


def _index_two_campuses():
    _index(
        "PICT_ONLY_TOKEN round robin quantum scheduling notes.",
        doc_id="pict-os",
        source="pict-os.pdf",
        institution_id="pict",
    )
    _index(
        "OTHER_INSTITUTION_TOKEN round robin quantum scheduling notes.",
        doc_id="other-os",
        source="other-os.pdf",
        institution_id="other-college",
    )


def test_two_argument_retrieve_resolves_unambiguous_institution():
    _index(
        "PICT_ONLY_TOKEN binary search invariant notes.",
        doc_id="pict-notes",
        source="pict-notes.pdf",
    )
    hits = retrieve("dsa-101", "binary search invariant")
    assert hits
    assert set(hits[0]) == {"chunk_id", "text", "source", "page"}
    assert all(hit["source"] == "pict-notes.pdf" for hit in hits)


@pytest.mark.parametrize("mode", MODES)
def test_institution_scoped_modes_exclude_other_campus(mode):
    _index_two_campuses()
    ranked = retrieve_ranked(
        "dsa-101",
        "round robin quantum",
        institution_id="pict",
        mode=mode,
    )
    assert ranked
    assert all(hit["source"] == "pict-os.pdf" for hit in ranked)
    assert all("OTHER_INSTITUTION_TOKEN" not in hit["text"] for hit in ranked)


@pytest.mark.parametrize("mode", MODES)
def test_institution_less_modes_fail_closed_when_ownership_is_ambiguous(mode):
    _index_two_campuses()
    with pytest.raises(ValueError, match="ambiguous"):
        retrieve_ranked("dsa-101", "round robin quantum", mode=mode)
    with pytest.raises(ValueError, match="ambiguous"):
        retrieve("dsa-101", "round robin quantum")


def test_authorized_retrieve_uses_principal_institution():
    _index_two_campuses()
    principal = RagPrincipal(
        user_id="faculty-1",
        role="faculty",
        institution_id="pict",
        course_ids=("dsa-101",),
    )
    hits = retrieve_authorized(principal, "dsa-101", "round robin quantum")
    assert hits
    assert all(hit["source"] == "pict-os.pdf" for hit in hits)
    outsider = RagPrincipal(
        user_id="faculty-9",
        role="faculty",
        institution_id="other-college",
        course_ids=("dbms-202",),
    )
    with pytest.raises(PermissionError, match="cannot retrieve"):
        retrieve_authorized(outsider, "dsa-101", "round robin quantum")


def _index_rewrite_notes():
    _index(
        "Binary search requires a sorted array and keeps the target inside [low, high].",
        doc_id="notes-dsa",
        source="dsa-notes.pdf",
    )


def _rewrite_request(**overrides):
    payload = {
        "question_id": "q1",
        "revision": 1,
        "original_text": "Explain the binary search invariant on a sorted array.",
        "marks": 8,
        "time_minutes": 15,
        "question_type": "written",
        "outcomes": ["CO2"],
        "course_id": "dsa-101",
        "institution_id": "pict",
        "actor_id": "faculty-1",
        "actor_role": "faculty",
    }
    payload.update(overrides)
    return payload


def test_approved_rewrite_becomes_stale_and_cannot_be_consumed():
    _index_rewrite_notes()
    service = get_rewrite_service()
    proposal = service.propose(_rewrite_request())
    approved = service.faculty_review(
        proposal.proposal_id,
        actor_id="faculty-1",
        actor_role="faculty",
        decision="approved",
    )
    assert approved.status == "approved"
    assert approved.approved_by == "faculty-1"
    stale_rows = service.refresh_staleness(
        "q1",
        {
            "question_id": "q1",
            "revision": 2,
            "original_text": "Explain binary search on a rotated sorted array.",
            "marks": 8,
            "time_minutes": 15,
            "question_type": "written",
            "outcomes": ["CO2"],
        },
    )
    historical = service.get(proposal.proposal_id)
    assert historical.status == "stale"
    assert historical.approved_by == "faculty-1"
    assert historical.rewritten_text == approved.rewritten_text
    assert all(item.status == "stale" for item in stale_rows)
    with pytest.raises(RewriteError, match="Stale"):
        service.faculty_review(
            proposal.proposal_id,
            actor_id="faculty-1",
            actor_role="faculty",
            decision="approved",
        )
    with pytest.raises(RewriteError, match="[Ss]tale|[Aa]pproved"):
        service.require_approved(proposal.proposal_id)


def test_stale_rewrite_cannot_seed_or_release_variants():
    _index_rewrite_notes()
    rewrite = get_rewrite_service()
    variants = get_variant_service()
    proposal = rewrite.propose(_rewrite_request())
    approved = rewrite.faculty_review(
        proposal.proposal_id,
        actor_id="faculty-1",
        actor_role="faculty",
        decision="approved",
    )
    batch = variants.generate(
        {
            "question_id": "q1",
            "source_kind": "rewrite",
            "source_status": "approved",
            "source_fingerprint": approved.source_fingerprint,
            "current_fingerprint": approved.source_fingerprint,
            "text": approved.rewritten_text,
            "marks": 8,
            "question_type": "written",
            "course_id": "dsa-101",
            "institution_id": "pict",
            "rewrite_proposal_id": approved.proposal_id,
            "count": 2,
        }
    )
    approved_batch = variants.faculty_review(
        batch.batch_id,
        actor_id="faculty-1",
        actor_role="faculty",
        decision="approved",
    )
    assert variants.student_records(approved_batch.batch_id)
    rewrite.refresh_staleness(
        "q1",
        {
            "question_id": "q1",
            "revision": 2,
            "original_text": "Explain binary search on a rotated sorted array.",
            "marks": 8,
            "time_minutes": 15,
            "question_type": "written",
            "outcomes": ["CO2"],
        },
    )
    historical = variants.get(approved_batch.batch_id)
    assert historical.approved_by == "faculty-1"
    assert historical.status == "stale"
    with pytest.raises(RewriteError, match="[Ss]tale|[Aa]pproved"):
        variants.generate(
            {
                "question_id": "q1",
                "source_kind": "rewrite",
                "source_status": "approved",
                "source_fingerprint": approved.source_fingerprint,
                "current_fingerprint": approved.source_fingerprint,
                "text": approved.rewritten_text,
                "marks": 8,
                "question_type": "written",
                "course_id": "dsa-101",
                "institution_id": "pict",
                "rewrite_proposal_id": approved.proposal_id,
                "count": 2,
                "seed": 11,
            }
        )
    with pytest.raises(RewriteError, match="[Ss]tale"):
        variants.student_records(approved_batch.batch_id)
    with pytest.raises(RewriteError, match="[Ss]tale"):
        variants.faculty_review(
            approved_batch.batch_id,
            actor_id="faculty-1",
            actor_role="faculty",
            decision="approved",
        )


def _gap_service(tmp_path) -> GapService:
    service = GapService(OutcomeStore(tmp_path / "outcomes"))
    service.register_course_outcomes(
        course_id="dsa-101",
        institution_id="pict",
        outcomes=[
            {"co_id": "CO2", "description": "Explain the binary search invariant", "approved": True},
            {"co_id": "CO3", "description": "Reverse a linked list", "approved": True},
        ],
        actor_id="faculty-1",
        actor_role="faculty",
    )
    questions = [
        {
            "question_id": "q1",
            "text": "Explain the binary search invariant on a sorted array.",
            "outcomes": ["CO2"],
            "course_id": "dsa-101",
            "institution_id": "pict",
        },
        {
            "question_id": "q2",
            "text": "Write a Python function to reverse a singly linked list.",
            "outcomes": ["CO3"],
            "course_id": "dsa-101",
            "institution_id": "pict",
        },
    ]
    service.register_questions("dsa-101", "pict", questions)
    for question in questions:
        service.suggest_mapping(question, actor_id="faculty-1", actor_role="faculty")
        service.confirm_mapping(
            course_id="dsa-101",
            institution_id="pict",
            question_id=question["question_id"],
            co_ids=question["outcomes"],
            actor_id="faculty-1",
            actor_role="faculty",
        )
    service.register_program_map(
        {
            "course_id": "dsa-101",
            "institution_id": "pict",
            "entries": [
                {"co_id": "CO2", "target_id": "PO1", "target_kind": "PO", "weight": 2},
                {"co_id": "CO3", "target_id": "PO1", "target_kind": "PO", "weight": 1},
            ],
        },
        actor_id="faculty-1",
        actor_role="faculty",
    )
    return service


def _evidence(**overrides):
    payload = {
        "evidence_id": "e1",
        "student_id": "s1",
        "course_id": "dsa-101",
        "institution_id": "pict",
        "question_id": "q1",
        "artifact_score": 0.8,
        "competency_score": 0.8,
        "max_score": 1.0,
        "status": "final",
        "labelled_fixture": True,
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize(
    "overrides, match",
    [
        ({"artifact_score": -0.1}, "score"),
        ({"competency_score": -1}, "score"),
        ({"artifact_score": 1.5, "max_score": 1.0}, "score"),
        ({"competency_score": 11, "max_score": 10}, "score"),
        ({"max_score": 0}, "maximum"),
        ({"max_score": -2}, "maximum"),
        ({"artifact_score": math.nan}, "finite"),
        ({"competency_score": math.inf}, "finite"),
        ({"max_score": math.nan}, "finite"),
    ],
)
def test_invalid_evidence_scores_are_rejected(tmp_path, overrides, match):
    _index_rewrite_notes()
    service = _gap_service(tmp_path)
    with pytest.raises(OutcomeError, match=match):
        service.ingest_evidence(
            course_id="dsa-101",
            institution_id="pict",
            records=[_evidence(**overrides)],
            student_ids=["s1"],
            actor_id="faculty-1",
            actor_role="faculty",
        )


@pytest.mark.parametrize("weight", [-1, 0, math.nan, math.inf])
def test_invalid_mapping_weights_are_rejected(tmp_path, weight):
    _index_rewrite_notes()
    service = GapService(OutcomeStore(tmp_path / "outcomes-weights"))
    service.register_course_outcomes(
        course_id="dsa-101",
        institution_id="pict",
        outcomes=[{"co_id": "CO2", "description": "Explain the binary search invariant", "approved": True}],
        actor_id="faculty-1",
        actor_role="faculty",
    )
    with pytest.raises(OutcomeError, match="weight"):
        service.register_program_map(
            {
                "course_id": "dsa-101",
                "institution_id": "pict",
                "entries": [
                    {"co_id": "CO2", "target_id": "PO1", "target_kind": "PO", "weight": weight}
                ],
            },
            actor_id="faculty-1",
            actor_role="faculty",
        )


def test_missing_evidence_stays_unavailable_not_zero(tmp_path):
    _index_rewrite_notes()
    service = _gap_service(tmp_path)
    service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=["s1", "s2"],
        records=[
            _evidence(evidence_id="e1", student_id="s1", artifact_score=None, competency_score=None),
            _evidence(evidence_id="e2", student_id="s2", artifact_score=0.5, competency_score=0.5),
        ],
        actor_id="faculty-1",
        actor_role="faculty",
    )
    report = service.course_gaps(
        course_id="dsa-101",
        institution_id="pict",
        actor_id="faculty-1",
        actor_role="faculty",
    )
    co2 = next(row for row in report.co_attainment if row.outcome_id == "CO2")
    assert co2.competency_attainment == pytest.approx(0.5)
    assert co2.missing_competency_count == 1
    assert co2.competency_attainment != 0


def test_partial_po_coverage_is_reported_without_changing_weighted_formula(tmp_path):
    _index_rewrite_notes()
    service = _gap_service(tmp_path)
    service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=["s1"],
        records=[_evidence(evidence_id="e1", student_id="s1", question_id="q1")],
        actor_id="faculty-1",
        actor_role="faculty",
    )
    report = service.course_gaps(
        course_id="dsa-101",
        institution_id="pict",
        actor_id="faculty-1",
        actor_role="faculty",
    )
    po1 = next(row for row in report.po_attainment if row.outcome_id == "PO1")
    co2 = next(row for row in report.co_attainment if row.outcome_id == "CO2")
    co3 = next(row for row in report.co_attainment if row.outcome_id == "CO3")
    assert co2.competency_attainment == pytest.approx(0.8)
    assert co3.competency_attainment is None
    assert po1.competency_attainment == pytest.approx(co2.competency_attainment)
    assert po1.coverage_status == "partial"
    assert po1.available_cos == ["CO2"]
    assert po1.missing_cos == ["CO3"]
    assert po1.mapped_weight_coverage == pytest.approx(2 / 3)


def test_complete_and_unavailable_po_coverage_are_distinguished(tmp_path):
    _index_rewrite_notes()
    service = _gap_service(tmp_path)
    empty = service.course_gaps(
        course_id="dsa-101",
        institution_id="pict",
        actor_id="faculty-1",
        actor_role="faculty",
    )
    po_empty = next(row for row in empty.po_attainment if row.outcome_id == "PO1")
    assert po_empty.coverage_status == "unavailable"
    assert po_empty.competency_attainment is None
    assert set(po_empty.missing_cos) == {"CO2", "CO3"}

    service.ingest_evidence(
        course_id="dsa-101",
        institution_id="pict",
        student_ids=["s1"],
        records=[
            _evidence(evidence_id="e1", student_id="s1", question_id="q1", competency_score=0.8),
            _evidence(
                evidence_id="e2",
                student_id="s1",
                question_id="q2",
                artifact_score=0.4,
                competency_score=0.4,
            ),
        ],
        actor_id="faculty-1",
        actor_role="faculty",
    )
    complete = service.course_gaps(
        course_id="dsa-101",
        institution_id="pict",
        actor_id="faculty-1",
        actor_role="faculty",
    )
    po1 = next(row for row in complete.po_attainment if row.outcome_id == "PO1")
    assert po1.coverage_status == "complete"
    assert po1.available_cos == ["CO2", "CO3"]
    assert po1.missing_cos == []
    assert po1.mapped_weight_coverage == pytest.approx(1.0)
    assert po1.competency_attainment == pytest.approx((2 * 0.8 + 1 * 0.4) / 3)


def test_error_classes_emit_contract_envelope():
    ingest = IngestError("invalid_scope", "institution_id and course_id are required.")
    rewrite = RewriteError("stale_proposal", "Stale proposals cannot be approved.")
    outcome = OutcomeError("invalid_score", "Score must be finite.")
    for error in (ingest, rewrite, outcome):
        envelope = error.as_envelope()
        assert set(envelope) == {"error"}
        assert envelope["error"]["code"] == error.code
        assert envelope["error"]["message"] == error.message


def test_p3_routers_use_contract_error_envelope():
    for relative in (
        "app/ingest/router.py",
        "app/rewrite/router.py",
        "app/rag/router.py",
    ):
        source = (ROOT / relative).read_text(encoding="utf-8")
        assert "as_envelope()" in source
        assert "detail=exc.as_dict()" not in source
        assert 'detail={"code":' not in source
        assert "detail={\"code\":" not in source
