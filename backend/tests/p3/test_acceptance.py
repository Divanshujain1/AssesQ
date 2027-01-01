"""Owner: P3 - Acceptance dataset integrity and recorded benchmark invariants."""

from __future__ import annotations

import json
from pathlib import Path

from tests.p3.acceptance.analytics_fixture import expected_report, evidence_records
from app.rag.relevance import overlap_count
from tests.p3.acceptance.catalog import (
    NOTES,
    QUESTION_GROUND_TRUTH,
    RIVERTON_NOTES,
    SYLLABI,
    corrected_retrieval_queries,
    development_relevance_queries,
    independent_holdout_queries,
    paraphrase_retrieval_queries,
    retrieval_queries,
    student_profiles,
)
from tests.p3.acceptance.generate import GROUND_TRUTH, generate_all, write_ground_truth

RESULTS = Path(__file__).resolve().parents[3] / "docs" / "p3_acceptance" / "acceptance_results.json"


def test_acceptance_catalog_meets_phase8_shape():
    assert len(NOTES) == 15
    assert len(student_profiles()) == 30
    assert len(retrieval_queries()) == 50
    assert len(paraphrase_retrieval_queries()) == 20
    assert len(development_relevance_queries()) == 9
    assert len(independent_holdout_queries()) == 12
    original = {item["id"]: item for item in retrieval_queries()}
    assert original["iso-inst-2"]["unsupported"] is False
    assert original["iso-inst-2"]["relevant_tokens"] == ["RIVERTON_DSA_TOKEN"]
    assert "DSA_SEARCH_P1" not in " ".join(line for page in RIVERTON_NOTES["pages"] for line in page)
    corrected = {item["id"]: item for item in corrected_retrieval_queries()}
    assert corrected["iso-inst-2"]["unsupported"] is True
    assert corrected["iso-inst-2"]["expected_classification"] == "expected_abstention"
    assert all(
        original[item_id]["unsupported"] == corrected[item_id]["unsupported"]
        for item_id in original
        if item_id != "iso-inst-2"
    )
    for item in paraphrase_retrieval_queries():
        blob = " ".join(
            line
            for note in NOTES
            if note["course_id"] == item["course_id"]
            for page in note["pages"]
            for line in page
        )
        blob += " " + " ".join(
            cell
            for note in NOTES
            if note["course_id"] == item["course_id"]
            for row in note.get("table") or []
            for cell in row
        )
        blob += " " + SYLLABI[item["course_id"]]["title"]
        blob += " " + " ".join(outcome["description"] for outcome in SYLLABI[item["course_id"]]["outcomes"])
        assert overlap_count(item["query"], blob) == 0
    for item in development_relevance_queries() + independent_holdout_queries():
        if not str(item.get("kind") or "").endswith("paraphrase"):
            continue
        blob = " ".join(
            line
            for note in NOTES
            if note["course_id"] == item["course_id"]
            for page in note["pages"]
            for line in page
        )
        blob += " " + " ".join(
            cell
            for note in NOTES
            if note["course_id"] == item["course_id"]
            for row in note.get("table") or []
            for cell in row
        )
        blob += " " + SYLLABI[item["course_id"]]["title"]
        blob += " " + " ".join(outcome["description"] for outcome in SYLLABI[item["course_id"]]["outcomes"])
        assert overlap_count(item["query"], blob) == 0
    assessable = sum(len(item["assessable"]) for item in QUESTION_GROUND_TRUTH.values())
    assert assessable >= 20
    kinds = {item["kind"] for item in retrieval_queries()}
    for required in {
        "keyword",
        "semantic",
        "multi_concept",
        "cross_course_terminology",
        "unsupported",
        "cross_institution",
    }:
        assert required in kinds


def test_ground_truth_is_written_before_documents_are_scored():
    write_ground_truth()
    labels = json.loads((GROUND_TRUTH / "labels.json").read_text(encoding="utf-8"))
    assert labels["labelled_before_system_run"] is True
    files = generate_all()
    assert files["dsa-searching"].is_file()
    assert files["paper:os-203"].is_file()
    expected = expected_report()
    assert expected["labelled_synthetic"] is True
    assert expected["student_count"] == 30
    assert any(row["status"] == "unreviewed" for row in evidence_records())


def test_recorded_acceptance_results_if_present():
    if not RESULTS.is_file():
        return
    payload = json.loads(RESULTS.read_text(encoding="utf-8"))
    assert payload["rag"]["query_count"] >= 45
    assert set(payload["rag"]["modes"]) == {"dense", "bm25", "hybrid", "rerank"}
    for mode in payload["rag"]["modes"].values():
        assert "recall_at_k" in mode
        assert "precision_at_k" in mode
        assert "mrr" in mode
        assert mode["latency_ms"]["p50"] is not None
        assert mode["latency_ms"]["p95"] is not None
    assert payload["analytics"]["labelled_synthetic"] is True
    assert payload["rewrite_variants"]["resilience_improvement_evaluable"] is False
    assert payload["dependencies"]["p2_llm"] == "unavailable_labelled_mock"
    assert payload["dependencies"]["p4_sandbox"] == "unavailable_pending"
