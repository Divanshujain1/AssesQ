"""Assignment and variant-assignment repository."""

from __future__ import annotations
from typing import Any
from app.db.session import Database, get_db


class AssignmentRepository:
    def __init__(self, database: Database | None = None): self.db = database or get_db()
    def create(self, record: dict[str, Any]) -> dict[str, Any]: self.db.assignments[record["id"]] = record; return record
    def get(self, assignment_id: str) -> dict[str, Any] | None: return self.db.assignments.get(assignment_id)
    def list_for_course(self, course_id: str) -> list[dict[str, Any]]: return [a for a in self.db.assignments.values() if a["course_id"] == course_id]
