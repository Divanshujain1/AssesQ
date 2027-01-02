"""Owner: P3 - Local question registry until P1 persists `questions` rows."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.ingest.config import ingest_root


class QuestionStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else ingest_root()
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "questions.json"
        self._lock = threading.Lock()
        self._rows: dict[str, dict[str, Any]] = {}
        self._load()

    def get_assignment(self, assignment_id: str) -> dict[str, Any] | None:
        row = self._rows.get(assignment_id)
        return json.loads(json.dumps(row)) if row else None

    def upsert_assignment(self, assignment_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._rows[assignment_id] = json.loads(json.dumps(payload))
            self._dump()
            return self.get_assignment(assignment_id) or {}

    def _load(self) -> None:
        if self.path.is_file():
            self._rows = json.loads(self.path.read_text(encoding="utf-8"))

    def _dump(self) -> None:
        self.path.write_text(json.dumps(self._rows, indent=2), encoding="utf-8")
