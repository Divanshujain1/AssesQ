"""Owner: P2 - FastAPI router integration tests for solver and marking endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.llm.cache import LLMCache
from app.llm.client import LLMClient
from app.llm.config import LLMConfig
from app.llm.telemetry import TelemetryLedger
from app.marking.router import router as marking_router
from app.marking.service import MarkingService, get_marking_service
from app.solver.router import router as solver_router
from app.solver.service import SolverService, get_solver_service
from app.solver.store import LocalSolverStore


def _build_test_client(tmp_path: Path) -> TestClient:
    cfg = LLMConfig(
        mock_mode=True,
        cache_dir=str(tmp_path / "cache"),
        solver_data_dir=str(tmp_path / "solver"),
    )
    llm_client = LLMClient(
        config=cfg,
        cache=LLMCache(cache_dir=tmp_path / "cache", enabled=True),
        telemetry=TelemetryLedger(),
    )
    solver_svc = SolverService(client=llm_client, store=LocalSolverStore(tmp_path / "solver"))
    marking_svc = MarkingService(client=llm_client, competency_provider=lambda _sid: None)

    app = FastAPI()
    app.include_router(solver_router)
    app.include_router(marking_router)
    app.dependency_overrides[get_solver_service] = lambda: solver_svc
    app.dependency_overrides[get_marking_service] = lambda: marking_svc
    return TestClient(app)


def test_solver_and_retest_endpoints_end_to_end(tmp_path: Path) -> None:
    client = _build_test_client(tmp_path)

    # Missing report uses standard contract error envelope.
    missing = client.get("/api/v1/assignments/does-not-exist/report")
    assert missing.status_code == 404
    assert "error" in missing.json() and "code" in missing.json()["error"]

    # Trigger stress test.
    stress = client.post(
        "/api/v1/assignments/a1/stress-test",
        json={
            "questions": [
                {
                    "id": "q1",
                    "text": "Implement binary search and state complexity.",
                    "marks": 10,
                    "time_minutes": 15,
                    "type": "code",
                    "rubric": [{"criterion": "Algorithm and complexity", "marks": 10}],
                }
            ]
        },
    )
    assert stress.status_code == 202
    assert stress.json()["status"] == "done"
    assert stress.json()["job_id"].startswith("job-")

    # Fetch baseline report.
    report = client.get("/api/v1/assignments/a1/report")
    assert report.status_code == 200
    body = report.json()
    assert body["resilience_score"] is not None
    assert body["labelled_mock"] is True
    assert len(body["solver_runs"]) == 3

    # Trigger re-test with rewritten question.
    retest = client.post(
        "/api/v1/assignments/a1/retest",
        json={
            "rewritten_questions": [
                {
                    "id": "q1",
                    "text": (
                        "Find the first failed build via a monotonic API with duplicate boundaries "
                        "and a query budget. Justify the invariant and handle empty input."
                    ),
                    "marks": 10,
                    "time_minutes": 20,
                    "type": "code",
                    "rubric": [{"criterion": "Invariant, edge cases, and budget", "marks": 10}],
                }
            ]
        },
    )
    assert retest.status_code == 200
    assert len(retest.json()["retest_comparisons"]) == 1


def test_score_submission_endpoint(tmp_path: Path) -> None:
    client = _build_test_client(tmp_path)
    resp = client.post(
        "/api/v1/submissions/sub-1/score",
        json={
            "question_id": "q1",
            "submission_text": "We maintain invariant lo < hi and check empty input edge cases.",
            "marks": 10,
            "rubric": [{"criterion": "Invariant and edge cases", "marks": 10}],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["artifact_score"] is not None
    assert data["competency_status"] == "pending_p4"
    assert data["competency_score"] is None
