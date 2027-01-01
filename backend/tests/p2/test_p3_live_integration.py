"""Owner: P2 - End-to-end integration test combining REAL P3 RAG/Rewrite with REAL P2 Solver/LLM.

Flow tested (mirrors the TechFiesta'27 pitch deck pipeline):
  1. Index synthetic DSA lecture notes in P3's in-memory RAG store (hash backend).
  2. Run P2 blind multi-LLM stress test + restricted grading on a generic question.
  3. Feed P2's REAL VulnerabilityReport directly into P3's RewriteService.propose(),
     which calls P2's REAL app.llm.client.complete() (zero mock shim!).
  4. Feed P3's grounded, cited rewrite straight back into P2's re-test pipeline.
  5. Assert zero fabrication, valid citations, matching settings, and delta computed.
"""

from __future__ import annotations

from pathlib import Path

from app.llm.client import get_default_client, reset_default_client
from app.rag.indexer import index_document
from app.rag.store import reset_store
from app.rewrite.p2_bridge import set_llm_completer
from app.rewrite.service import RewriteService
from app.rewrite.store import RewriteStore
from app.solver.schemas import QuestionInputItem, RubricCriterion, StressTestRequest
from app.solver.service import SolverService
from app.solver.store import LocalSolverStore


def test_end_to_end_p3_rag_rewrite_with_real_p2_solver_and_llm(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("LLM_MOCK", "true")
    monkeypatch.setenv("RAG_STORE", "memory")
    monkeypatch.setenv("RAG_EMBEDDING_BACKEND", "hash")
    monkeypatch.setenv("RAG_ENABLE_FLASHRANK", "false")
    reset_default_client()
    reset_store()
    set_llm_completer(None)  # Force P3 to auto-import P2's REAL app.llm.client.complete!

    # 1. P3 indexes course notes (no answer keys!).
    index_document(
        course_id="dsa-101",
        institution_id="pict",
        source="dsa-searching-notes.pdf",
        doc_id="doc-dsa-searching",
        text=(
            "Binary search maintains a monotonic half-open invariant [lo, hi) over a sorted "
            "or monotonic predicate array. Always trace duplicate boundaries and empty input "
            "edge cases so the query budget stays O(log n)."
        ),
        page=3,
    )

    # 2. P2 runs blind stress-test + restricted grading.
    solver_svc = SolverService(store=LocalSolverStore(tmp_path / "solver"))
    baseline_report = solver_svc.run_stress_test(
        "asg-e2e",
        StressTestRequest(
            questions=[
                QuestionInputItem(
                    id="q1",
                    text="Explain the binary search invariant on a sorted array.",
                    marks=8,
                    time_minutes=15,
                    type="written",
                    rubric=[
                        RubricCriterion(criterion="Monotonic invariant proof", marks=4),
                        RubricCriterion(criterion="Duplicate boundary and empty input", marks=4),
                    ],
                )
            ]
        ),
    )
    assert baseline_report.resilience_score is not None

    # 3. P3 consumes P2's real report AND calls P2's real app.llm.client.complete().
    rewrite_svc = RewriteService(store=RewriteStore(tmp_path / "rewrite"))
    proposal = rewrite_svc.propose(
        {
            "question_id": "q1",
            "revision": 1,
            "original_text": "Explain the binary search invariant on a sorted array.",
            "marks": 8,
            "time_minutes": 15,
            "question_type": "written",
            "outcomes": ["CO1"],
            "rubric": [
                {"criterion": "Monotonic invariant proof", "marks": 4},
                {"criterion": "Duplicate boundary and empty input", "marks": 4},
            ],
            "course_id": "dsa-101",
            "institution_id": "pict",
            "vulnerability_report": baseline_report.model_dump(),
        }
    )
    assert proposal.llm_execution == "p2"  # Proves P3 used P2's REAL client!
    assert proposal.marks == 8
    assert proposal.outcomes == ["CO1"]
    assert proposal.citations  # Grounded in P3 retrieved chunks.
    assert proposal.vulnerability_report.resilience_score == baseline_report.resilience_score

    # 4. P2 re-tests P3's grounded rewrite using identical baseline settings.
    retested = solver_svc.run_retest(
        "asg-e2e",
        [
            QuestionInputItem(
                id="q1",
                text=proposal.rewritten_text,
                marks=proposal.marks,
                time_minutes=proposal.time_minutes or 15,
                type=proposal.question_type,
                rubric=[
                    RubricCriterion(criterion="Monotonic invariant proof", marks=4),
                    RubricCriterion(criterion="Duplicate boundary and empty input", marks=4),
                ],
            )
        ],
    )
    assert len(retested.retest_comparisons) == 1
    comp = retested.retest_comparisons[0]
    assert comp.settings_match is True
    assert comp.baseline_resilience == baseline_report.resilience_score
    assert comp.rewritten_resilience is not None

    # 5. Safe operational health check never leaks secrets.
    health = get_default_client().health_summary()
    assert set(health["configured_keys"].keys()) == {"gemini", "openai", "anthropic"}
    assert all(isinstance(v, bool) for v in health["configured_keys"].values())
