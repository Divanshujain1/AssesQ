"""Owner: P3 - Local document registry used until P1 persists `documents` rows."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.ingest.config import ingest_root


class DocumentRegistry:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else ingest_root()
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "registry.json"
        self._lock = threading.Lock()
        self._rows: dict[str, dict[str, Any]] = {}
        self._load()

    def get(self, doc_id: str) -> dict[str, Any] | None:
        row = self._rows.get(doc_id)
        return dict(row) if row else None

    def upsert(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._rows[record["doc_id"]] = dict(record)
            self._dump()
            return dict(record)

    def find_duplicate(self, *, course_id: str, sha256: str) -> dict[str, Any] | None:
        for row in self._rows.values():
            if (
                row.get("course_id") == course_id
                and row.get("sha256") == sha256
                and row.get("status") not in {"failed", "rejected", "replaced"}
            ):
                return dict(row)
        return None

    def list_course(self, course_id: str) -> list[dict[str, Any]]:
        return [dict(row) for row in self._rows.values() if row.get("course_id") == course_id]

    def _load(self) -> None:
        if self.path.is_file():
            self._rows = json.loads(self.path.read_text(encoding="utf-8"))

    def _dump(self) -> None:
        self.path.write_text(json.dumps(self._rows, indent=2), encoding="utf-8")
