"""Course and enrolment repository over the configured persistence boundary."""

from __future__ import annotations

from typing import Any
from app.db.session import Database, get_db


class CourseRepository:
    def __init__(self, database: Database | None = None): self.db = database or get_db()
    def create(self, record: dict[str, Any]) -> dict[str, Any]: self.db.courses[record["id"]] = record; return record
    def get(self, course_id: str) -> dict[str, Any] | None: return self.db.courses.get(course_id)
    def list_for_user(self, user_id: str) -> list[dict[str, Any]]:
        return [c for c in self.db.courses.values() if c["owner_id"] == user_id or (user_id, c["id"]) in self.db.enrolments]
    def enrol(self, course_id: str, student_id: str, record: dict[str, Any]) -> dict[str, Any]:
        self.db.enrolments[(student_id, course_id)] = record
        return record
