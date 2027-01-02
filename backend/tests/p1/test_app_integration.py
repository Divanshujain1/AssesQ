"""Small API smoke test for the assembled P1/P2/P3 application."""

from fastapi.testclient import TestClient
from app.auth.jwt import create_dev_token
from app.db.session import reset_db
from app.main import app


def test_app_health_contract_and_course_crud():
    reset_db()
    client = TestClient(app)
    faculty = create_dev_token({"sub": "faculty-1", "role": "faculty", "institution_id": "inst-1"})
    headers = {"Authorization": f"Bearer {faculty}"}
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/courses", headers=headers).status_code == 200
    course = client.post("/api/v1/courses", json={"name": "Algorithms", "code": "ALG-1"}, headers=headers)
    assert course.status_code == 201
    assignment = client.post("/api/v1/assignments", json={"course_id": course.json()["id"], "title": "Quiz"}, headers=headers)
    assert assignment.status_code == 201
    assert client.get(f"/api/v1/assignments/{assignment.json()['id']}", headers=headers).status_code == 200


def test_error_envelope_is_consistent():
    client = TestClient(app)
    response = client.get("/api/v1/assignments/missing")
    assert response.status_code == 401
    assert set(response.json()) == {"error"}
    assert set(response.json()["error"]) == {"code", "message"}


def test_p2_stress_report_and_score_are_mounted():
    client = TestClient(app)
    stress = client.post("/api/v1/assignments/a1/stress-test", json={"questions": [{"id": "q1", "text": "Explain a loop.", "marks": 5, "rubric": [{"criterion": "Correctness", "marks": 5}]}]})
    assert stress.status_code == 202
    assert client.get("/api/v1/assignments/a1/report").status_code == 200
    score = client.post("/api/v1/submissions/s1/score", json={"question_id": "q1", "submission_text": "The loop terminates.", "marks": 5, "rubric": [{"criterion": "Correctness", "marks": 5}]})
    assert score.status_code == 200
