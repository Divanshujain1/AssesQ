"""Versioned submission repository."""

from __future__ import annotations
from typing import Any
from app.db.session import Database, get_db


class SubmissionRepository:
    def __init__(self, database: Database | None = None): self.db = database or get_db()
    def create(self, record: dict[str, Any]) -> dict[str, Any]: self.db.submissions[record["id"]] = record; return record
    def get(self, submission_id: str) -> dict[str, Any] | None: return self.db.submissions.get(submission_id)
    def for_assignment_student(self, assignment_id: str, student_id: str) -> list[dict[str, Any]]:
        return [s for s in self.db.submissions.values() if s["assignment_id"] == assignment_id and s["student_id"] == student_id]
