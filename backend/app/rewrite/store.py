"""Owner: P3 - Local rewrite proposal store. Original questions stay immutable."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.ingest.config import BACKEND_ROOT

DEFAULT_REWRITE_ROOT = BACKEND_ROOT / "data" / "rewrite"


class RewriteStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else DEFAULT_REWRITE_ROOT
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "proposals.json"
        self._lock = threading.Lock()
        self._rows: dict[str, dict[str, Any]] = {}
        self._load()

    def upsert(self, proposal: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._rows[proposal["proposal_id"]] = json.loads(json.dumps(proposal))
            self._dump()
            return json.loads(json.dumps(proposal))

    def get(self, proposal_id: str) -> dict[str, Any] | None:
        row = self._rows.get(proposal_id)
        return json.loads(json.dumps(row)) if row else None

    def list_for_question(self, question_id: str) -> list[dict[str, Any]]:
        rows = [row for row in self._rows.values() if row.get("question_id") == question_id]
        rows.sort(key=lambda item: int(item.get("rewrite_version") or 0))
        return json.loads(json.dumps(rows))

    def next_version(self, question_id: str) -> int:
        versions = [int(row.get("rewrite_version") or 0) for row in self.list_for_question(question_id)]
        return (max(versions) if versions else 0) + 1

    def _load(self) -> None:
        if self.path.is_file():
            self._rows = json.loads(self.path.read_text(encoding="utf-8"))

    def _dump(self) -> None:
        self.path.write_text(json.dumps(self._rows, indent=2), encoding="utf-8")
