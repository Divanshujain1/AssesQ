"""Owner: P3 - Versioned outcome catalogs, mappings, and consumed evidence."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.ingest.config import BACKEND_ROOT

DEFAULT_OUTCOME_ROOT = BACKEND_ROOT / "data" / "outcomes"


class OutcomeStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else DEFAULT_OUTCOME_ROOT
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "outcomes.json"
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {
            "course_outcomes": {},
            "question_maps": {},
            "program_maps": {},
            "evidence": {},
            "cohorts": {},
        }
        self._load()

    def _course_key(self, institution_id: str, course_id: str) -> str:
        return f"{institution_id}::{course_id}"

    def put_course_outcomes(self, institution_id: str, course_id: str, rows: list[dict[str, Any]]) -> None:
        with self._lock:
            self._data["course_outcomes"][self._course_key(institution_id, course_id)] = rows
            self._dump()

    def get_course_outcomes(self, institution_id: str, course_id: str) -> list[dict[str, Any]]:
        return json.loads(
            json.dumps(self._data["course_outcomes"].get(self._course_key(institution_id, course_id)) or [])
        )

    def put_question_map(self, institution_id: str, course_id: str, question_id: str, row: dict[str, Any]) -> None:
        with self._lock:
            key = self._course_key(institution_id, course_id)
            bucket = self._data["question_maps"].setdefault(key, {})
            bucket[question_id] = json.loads(json.dumps(row))
            self._dump()

    def get_question_map(self, institution_id: str, course_id: str, question_id: str) -> dict[str, Any] | None:
        bucket = self._data["question_maps"].get(self._course_key(institution_id, course_id)) or {}
        row = bucket.get(question_id)
        return json.loads(json.dumps(row)) if row else None

    def list_question_maps(self, institution_id: str, course_id: str) -> list[dict[str, Any]]:
        bucket = self._data["question_maps"].get(self._course_key(institution_id, course_id)) or {}
        return json.loads(json.dumps(list(bucket.values())))

    def next_program_version(self, institution_id: str, course_id: str) -> int:
        versions = [
            int(item.get("version") or 0)
            for item in self.list_program_maps(institution_id, course_id)
        ]
        return (max(versions) if versions else 0) + 1

    def put_program_map(self, row: dict[str, Any]) -> None:
        with self._lock:
            key = self._course_key(row["institution_id"], row["course_id"])
            bucket = self._data["program_maps"].setdefault(key, [])
            bucket.append(json.loads(json.dumps(row)))
            self._dump()

    def list_program_maps(self, institution_id: str, course_id: str) -> list[dict[str, Any]]:
        return json.loads(
            json.dumps(self._data["program_maps"].get(self._course_key(institution_id, course_id)) or [])
        )

    def latest_program_map(self, institution_id: str, course_id: str) -> dict[str, Any] | None:
        rows = [item for item in self.list_program_maps(institution_id, course_id) if item.get("approved")]
        if not rows:
            return None
        rows.sort(key=lambda item: int(item.get("version") or 0))
        return rows[-1]

    def put_evidence(self, institution_id: str, course_id: str, rows: list[dict[str, Any]]) -> None:
        with self._lock:
            self._data["evidence"][self._course_key(institution_id, course_id)] = json.loads(json.dumps(rows))
            self._dump()

    def get_evidence(self, institution_id: str, course_id: str) -> list[dict[str, Any]]:
        return json.loads(
            json.dumps(self._data["evidence"].get(self._course_key(institution_id, course_id)) or [])
        )

    def put_cohort(self, institution_id: str, course_id: str, student_ids: list[str]) -> None:
        with self._lock:
            self._data["cohorts"][self._course_key(institution_id, course_id)] = list(student_ids)
            self._dump()

    def get_cohort(self, institution_id: str, course_id: str) -> list[str]:
        return list(self._data["cohorts"].get(self._course_key(institution_id, course_id)) or [])

    def _load(self) -> None:
        if self.path.is_file():
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            self._data.update(loaded)

    def _dump(self) -> None:
        self.path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
