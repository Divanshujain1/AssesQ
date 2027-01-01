"""Owner: P3 - Equivalent variants, constraint checks, sandbox verification, and faculty gates."""

from __future__ import annotations

import os

import pytest

os.environ["RAG_STORE"] = "memory"
os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
os.environ["RAG_ENABLE_FLASHRANK"] = "false"

from app.rag.indexer import index_document
from app.rag.retriever import retrieve
from app.rag.store import reset_store
from app.rewrite.errors import RewriteError
from app.rewrite.p2_bridge import set_llm_completer
from app.rewrite.sandbox_bridge import last_sandbox_call, last_sandbox_execution, reset_sandbox_bridge, set_sandbox_runner
from app.rewrite.service import RewriteService, reset_rewrite_service
from app.rewrite.store import RewriteStore
from app.rewrite.variant_generator import generate_code_inputs
from app.rewrite.variant_service import VariantService, reset_variant_service
from app.rewrite.variant_store import VariantStore
from app.rewrite.variant_validate import blocking_codes, validate_variant
from app.rewrite.variant_schemas import VariantRecord, VariantRequest


COURSE_NOTES = (
    "Binary search requires a sorted array and keeps the target inside [low, high]. "
    "The loop invariant is that discarded halves cannot contain the target."
)


@pytest.fixture(autouse=True)
def _variant_env(tmp_path, monkeypatch):
    os.environ["RAG_STORE"] = "memory"
    os.environ["RAG_EMBEDDING_BACKEND"] = "hash"
    os.environ["RAG_ENABLE_FLASHRANK"] = "false"
    monkeypatch.setenv("VARIANT_DATA_DIR", str(tmp_path / "variants"))
    monkeypatch.setenv("REWRITE_DATA_DIR", str(tmp_path / "rewrite"))
    reset_store()
    reset_rewrite_service()
    reset_variant_service()
    reset_sandbox_bridge()
    set_llm_completer(None)
    yield
    set_llm_completer(None)
    set_sandbox_runner(None)
    reset_sandbox_bridge()
    reset_store()
    reset_rewrite_service()
    reset_variant_service()


@pytest.fixture
def service(tmp_path) -> VariantService:
    return VariantService(VariantStore(tmp_path / "variants"))


@pytest.fixture
def rewrite_service(tmp_path) -> RewriteService:
    return RewriteService(RewriteStore(tmp_path / "rewrite"))


def _index_course():
    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="dsa-notes.pdf",
        text=COURSE_NOTES,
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


def _request(**overrides):
    payload = {
        "question_id": "q1",
        "revision": 1,
        "source_kind": "original",
        "source_status": "approved",
        "source_fingerprint": "q1|1|Explain the binary search invariant on a sorted array.|8",
        "current_fingerprint": "q1|1|Explain the binary search invariant on a sorted array.|8",
        "text": "Explain the binary search invariant on a sorted array.",
        "marks": 8,
        "time_minutes": 15,
        "question_type": "written",
        "outcomes": ["CO2"],
        "rubric": [{"criterion": "States the invariant", "marks": 4}],
        "ai_policy": "prohibit",
        "complexity": "O(log n) reasoning",
        "course_id": "dsa-101",
        "institution_id": "pict",
        "count": 3,
        "seed": 7,
        "actor_id": "faculty-1",
        "actor_role": "faculty",
    }
    payload.update(overrides)
    return payload


def test_written_design_and_code_variants_preserve_constraints(service):
    _index_course()
    written = service.generate(_request())
    design = service.generate(
        _request(
            question_id="q3",
            text="Design a hash table for storing student records.",
            source_fingerprint="q3|1|design-hash|8",
            current_fingerprint="q3|1|design-hash|8",
            question_type="design",
            outcomes=["CO4"],
            complexity="comparable design depth",
        )
    )
    code = service.generate(
        _request(
            question_id="q2",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="q2|1|code-search|6",
            current_fingerprint="q2|1|code-search|6",
            question_type="code",
            marks=6,
            outcomes=["CO3"],
            rubric=[{"criterion": "Correct search", "marks": 6}],
            complexity="O(log n)",
            reference_solution="# trusted reference binary_search",
        )
    )
    for batch, marks, outcomes, qtype, policy in (
        (written, 8, ["CO2"], "written", "prohibit"),
        (design, 8, ["CO4"], "design", "prohibit"),
        (code, 6, ["CO3"], "code", "prohibit"),
    ):
        assert batch.status == "needs_review"
        assert len(batch.variants) == 3
        texts = [item.text for item in batch.variants]
        assert len(set(texts)) == 3
        for item in batch.variants:
            assert item.marks == marks
            assert item.outcomes == outcomes
            assert item.question_type == qtype
            assert item.ai_policy == policy
            assert item.time_minutes == 15
            assert item.rubric
            assert item.citations
            assert item.status == "needs_review"
            assert any(w["code"] == "faculty_review_required" for w in item.warnings)
            assert any(w["code"] == "equivalence_not_proven" for w in item.warnings)
            assert any(w["code"] == "difficulty_uncertain" for w in item.warnings)
            assert any(w["code"] == "structural_validation_only" for w in item.warnings)
            assert all(citation.source.startswith("dsa-") for citation in item.citations)
    assert written.variants[0].llm_execution == "mock"
    assert design.variants[0].llm_execution == "mock"
    assert code.variants[0].llm_execution == "deterministic"
    assert all(item.inputs for item in code.variants)


def test_deterministic_parameter_generation_and_distinct_inputs(service):
    _index_course()
    first = generate_code_inputs(11, 0, "binary search on a sorted array")
    second = generate_code_inputs(11, 0, "binary search on a sorted array")
    third = generate_code_inputs(11, 1, "binary search on a sorted array")
    assert first == second
    assert first != third
    assert len({repr(item) for item in first}) == len(first)

    batch = service.generate(
        _request(
            question_id="q-det",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="det",
            current_fingerprint="det",
            question_type="code",
            seed=11,
            reference_solution="# trusted reference binary_search",
        )
    )
    again = service.generate(
        _request(
            question_id="q-det-2",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="det2",
            current_fingerprint="det2",
            question_type="code",
            seed=11,
            reference_solution="# trusted reference binary_search",
        )
    )
    assert [item.inputs for item in batch.variants] == [item.inputs for item in again.variants]
    all_inputs = [repr(case) for item in batch.variants for case in item.inputs]
    assert len(all_inputs) == len(set(all_inputs))


def test_duplicate_and_structurally_redundant_variants_are_rejected(service, monkeypatch):
    _index_course()
    calls = {"n": 0}

    def fake_generate(request, *, index, citations):
        calls["n"] += 1
        return (
            "Consider a campus library catalogue. Explain the binary search invariant on a sorted array.",
            "scenario",
            [],
            "mock",
            "mock-variant",
            "p3-variant-v1-mock",
        )

    monkeypatch.setattr("app.rewrite.variant_service.generate_variant_text", fake_generate)
    batch = service.generate(_request(count=3))
    assert calls["n"] == 3
    assert len(batch.variants) == 1
    assert len(batch.rejected) == 2
    assert all("exact_duplicate" in item["codes"] for item in batch.rejected)

    request = VariantRequest(**_request())
    original = VariantRecord(
        variant_id="var_a",
        question_id="q1",
        revision=1,
        variant_version=1,
        text="Consider a campus library catalogue. Explain the binary search invariant.",
        strategy="scenario",
        marks=8,
        time_minutes=15,
        outcomes=["CO2"],
        question_type="written",
        rubric=[{"criterion": "States the invariant", "marks": 4}],
        citations=[],
        source_kind="original",
        source_fingerprint="q1",
        seed=1,
        llm_execution="mock",
        sandbox_execution="not_applicable",
        verification_status="not_applicable",
        model="mock-variant",
        prompt_version="p3-variant-v1-mock",
    )
    duplicate = original.model_copy(update={"variant_id": "var_b", "text": original.text})
    warnings = validate_variant(request, duplicate, accepted=[original], retrieved_ids=set())
    assert "exact_duplicate" in blocking_codes(warnings)

    structural = original.model_copy(
        update={
            "variant_id": "var_c",
            "text": "Consider a campus library catalogue. Explain the binary search invariant 12.",
        }
    )
    source_like = original.model_copy(
        update={"text": "Consider a campus library catalogue. Explain the binary search invariant 7."}
    )
    structural_warnings = validate_variant(
        request,
        structural,
        accepted=[source_like],
        retrieved_ids=set(),
    )
    assert "structural_duplicate" in {item["code"] for item in structural_warnings}


def test_valid_and_invalid_citations(service):
    _index_course()
    hits = retrieve("dsa-101", "binary search invariant", institution_id="pict")
    assert hits
    valid = service.generate(
        _request(
            citations=[
                {
                    "chunk_id": hits[0]["chunk_id"],
                    "source": hits[0]["source"],
                    "page": hits[0]["page"],
                    "text": hits[0]["text"],
                }
            ]
        )
    )
    assert valid.variants[0].citations[0].chunk_id == hits[0]["chunk_id"]
    with pytest.raises(RewriteError, match="citations"):
        service.generate(
            _request(
                question_id="q-fab",
                citations=[
                    {
                        "chunk_id": "fabricated-chunk",
                        "source": "dsa-notes.pdf",
                        "page": 4,
                        "text": "not retrieved",
                    }
                ],
            )
        )


def test_expected_output_verification_uses_sandbox_interface_and_stays_pending_without_p4(service):
    _index_course()
    batch = service.generate(
        _request(
            question_id="q-code",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="code",
            current_fingerprint="code",
            question_type="code",
            marks=6,
            reference_solution="# trusted reference binary_search",
        )
    )
    call = last_sandbox_call()
    assert call is not None
    assert call["code"] == "# trusted reference binary_search"
    assert call["language"] == "python"
    assert call["host_execution"] is False
    assert call["tests"]
    assert last_sandbox_execution() == "mock"
    assert all(item.sandbox_execution == "mock" for item in batch.variants)
    assert all(item.verification_status == "pending" for item in batch.variants)
    private = service.private_cases(batch.variants[0].variant_id)
    assert private
    assert all(case["expected_output"] is None for case in private)
    assert any(case["visibility"] == "hidden" for case in private)

    class FixtureP4:
        def __call__(self, code, language, tests):
            return {
                "results": [
                    {"status": "ok", "output": {"index": idx, "code_len": len(code)}}
                    for idx, _ in enumerate(tests)
                ]
            }

    set_sandbox_runner(FixtureP4())
    verified = service.generate(
        _request(
            question_id="q-code-verified",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="code-v",
            current_fingerprint="code-v",
            question_type="code",
            marks=6,
            seed=3,
            reference_solution="# trusted reference binary_search",
        )
    )
    assert all(item.sandbox_execution == "p4" for item in verified.variants)
    assert all(item.verification_status == "verified" for item in verified.variants)
    stored = service.private_cases(verified.variants[0].variant_id)
    assert stored[0]["expected_output"]["code_len"] == len("# trusted reference binary_search")

    class LabelledMock:
        labelled_mock = True

        def __call__(self, code, language, tests):
            return {"results": [{"status": "ok", "output": 99} for _ in tests]}

    set_sandbox_runner(LabelledMock())
    mocked = service.generate(
        _request(
            question_id="q-code-mock",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="code-m",
            current_fingerprint="code-m",
            question_type="code",
            marks=6,
            seed=5,
            reference_solution="# trusted reference binary_search",
        )
    )
    assert all(item.verification_status == "pending" for item in mocked.variants)
    mocked_cases = service.private_cases(mocked.variants[0].variant_id)
    assert all(case["expected_output"] is None for case in mocked_cases)


def test_answer_keys_and_hidden_tests_are_excluded_from_student_records_and_rag(service):
    _index_course()
    with pytest.raises(ValueError, match="Answer keys"):
        index_document(
            course_id="dsa-101",
            institution_id="pict",
            source="answer_key.pdf",
            text="ANSWER_KEY_TOKEN the solution is index 3. hidden test [1,2,3]",
            doc_id="key-1",
            page=1,
            doc_kind="answer_key",
            strategy="metadata_aware",
        )
    batch = service.generate(
        _request(
            question_id="q-code-hide",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="hide",
            current_fingerprint="hide",
            question_type="code",
            marks=6,
            reference_solution="# trusted reference SECRET_REFERENCE_SOLUTION",
        )
    )
    blob = " ".join(item.text for item in batch.variants).lower()
    assert "answer_key_token" not in blob
    assert "secret_reference_solution" not in blob
    with pytest.raises(RewriteError, match="Unapproved"):
        service.student_records(batch.batch_id)
    with pytest.raises(RewriteError, match="pending or failed"):
        service.faculty_review(
            batch.batch_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
        )

    class FixtureP4:
        def __call__(self, code, language, tests):
            return {"results": [{"status": "ok", "output": idx} for idx, _ in enumerate(tests)]}

    set_sandbox_runner(FixtureP4())
    verified = service.generate(
        _request(
            question_id="q-code-hide-verified",
            text="Write a Python function that performs binary search on a sorted array.",
            source_fingerprint="hide-verified",
            current_fingerprint="hide-verified",
            question_type="code",
            marks=6,
            seed=9,
            reference_solution="# trusted reference SECRET_REFERENCE_SOLUTION",
        )
    )
    approved = service.faculty_review(
        verified.batch_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
    )
    records = service.student_records(approved.batch_id)
    student_blob = str(records).lower()
    assert "answer key" not in student_blob
    assert "hidden test" not in student_blob
    assert "reference_solution" not in student_blob
    assert "expected_output" not in student_blob
    assert "secret_reference_solution" not in student_blob
    assert all("inputs" not in record for record in records)
    hits = retrieve("dsa-101", "ANSWER_KEY_TOKEN binary search", institution_id="pict")
    assert all("ANSWER_KEY_TOKEN" not in hit["text"] for hit in hits)


def test_stale_and_unapproved_sources_are_rejected(service):
    _index_course()
    with pytest.raises(RewriteError, match="faculty-approved"):
        service.generate(_request(source_status="needs_review"))
    with pytest.raises(RewriteError, match="stale"):
        service.generate(
            _request(
                source_fingerprint="old",
                current_fingerprint="new",
            )
        )
    batch = service.generate(_request(question_id="q-stale"))
    stale = service.refresh_staleness("q-stale", "changed-fingerprint")
    assert stale[0].status == "stale"
    with pytest.raises(RewriteError, match="Stale"):
        service.faculty_review(
            batch.batch_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
        )
    assignable = service.generate(_request(question_id="q-stale-assign"))
    approved = service.faculty_review(
        assignable.batch_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
    )
    service.refresh_staleness("q-stale-assign", "changed-again")
    with pytest.raises(RewriteError, match="Stale"):
        service.student_records(approved.batch_id)


def test_faculty_review_permissions_and_publish_allocate_blocked(service):
    _index_course()
    batch = service.generate(_request(actor_role="agent", actor_id="variant-agent"))
    with pytest.raises(RewriteError, match="Only faculty"):
        service.faculty_review(
            batch.batch_id,
            actor_id="variant-agent",
            actor_role="agent",
            decision="approved",
        )
    approved = service.faculty_review(
        batch.batch_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
    )
    assert approved.status == "approved"
    retest = service.records_for_retest(approved.batch_id)
    assert retest
    assert all("question_text" in row for row in retest)
    assert all("expected_output" not in row for row in retest)
    with pytest.raises(RewriteError, match="P1"):
        service.publish(approved.batch_id)
    with pytest.raises(RewriteError, match="P1"):
        service.allocate(approved.batch_id)


def test_or_group_and_subquestion_relationships_are_preserved(service, rewrite_service):
    _index_course()
    with pytest.raises(RewriteError, match="Parent question headings"):
        service.generate(
            _request(
                question_id="q-parent",
                text="Answer the following:",
                marks=0,
                children_ids=["q-child-a", "q-child-b"],
                source_fingerprint="parent",
                current_fingerprint="parent",
            )
        )
    child = service.generate(
        _request(
            question_id="q-child-a",
            text="Explain the binary search invariant on a sorted array.",
            parent_id="q-parent",
            source_fingerprint="child",
            current_fingerprint="child",
        )
    )
    assert all(item.parent_id == "q-parent" for item in child.variants)
    or_item = service.generate(
        _request(
            question_id="q-or-1",
            text="Design a hash table for storing student records.",
            question_type="design",
            or_group="or-7",
            or_sibling_ids=["q-or-2"],
            source_fingerprint="or",
            current_fingerprint="or",
        )
    )
    assert all(item.or_group == "or-7" for item in or_item.variants)
    assert all(item.or_sibling_ids == ["q-or-2"] for item in or_item.variants)

    proposal = rewrite_service.propose(
        {
            "question_id": "q-rw",
            "original_text": "Explain the binary search invariant on a sorted array.",
            "marks": 8,
            "time_minutes": 15,
            "question_type": "written",
            "outcomes": ["CO2"],
            "rubric": [{"criterion": "States the invariant", "marks": 4}],
            "course_id": "dsa-101",
            "institution_id": "pict",
        }
    )
    rewrite_service.faculty_review(
        proposal.proposal_id, actor_id="faculty-1", actor_role="faculty", decision="approved"
    )
    approved = rewrite_service.get(proposal.proposal_id)
    variants = service.generate(
        _request(
            question_id="q-rw",
            text=approved.rewritten_text,
            source_kind="rewrite",
            rewrite_proposal_id=approved.proposal_id,
            source_fingerprint=approved.source_fingerprint,
            current_fingerprint=approved.source_fingerprint,
        )
    )
    assert variants.source_kind == "rewrite"
    assert rewrite_service.get(proposal.proposal_id).original_text == proposal.original_text
    assert rewrite_service.get(proposal.proposal_id).rewritten_text == approved.rewritten_text
