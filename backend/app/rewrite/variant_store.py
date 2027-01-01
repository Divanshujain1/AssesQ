"""Owner: P3 - Versioned variant proposal store. Hidden cases stay off student records."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.ingest.config import BACKEND_ROOT

DEFAULT_VARIANT_ROOT = BACKEND_ROOT / "data" / "variants"


class VariantStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else DEFAULT_VARIANT_ROOT
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "batches.json"
        self.private_path = self.root / "private_cases.json"
        self._lock = threading.Lock()
        self._rows: dict[str, dict[str, Any]] = {}
        self._private: dict[str, Any] = {}
        self._load()

    def upsert_batch(self, batch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._rows[batch["batch_id"]] = json.loads(json.dumps(batch))
            self._dump()
            return json.loads(json.dumps(batch))

    def get_batch(self, batch_id: str) -> dict[str, Any] | None:
        row = self._rows.get(batch_id)
        return json.loads(json.dumps(row)) if row else None

    def list_for_question(self, question_id: str) -> list[dict[str, Any]]:
        rows = [row for row in self._rows.values() if row.get("question_id") == question_id]
        return json.loads(json.dumps(rows))

    def next_version(self, question_id: str) -> int:
        versions = []
        for batch in self.list_for_question(question_id):
            for variant in batch.get("variants") or []:
                versions.append(int(variant.get("variant_version") or 0))
        return (max(versions) if versions else 0) + 1

    def store_private_cases(self, variant_id: str, cases: list[dict[str, Any]]) -> None:
        with self._lock:
            self._private[variant_id] = json.loads(json.dumps(cases))
            self._dump()

    def get_private_cases(self, variant_id: str) -> list[dict[str, Any]]:
        return json.loads(json.dumps(self._private.get(variant_id) or []))

    def _load(self) -> None:
        if self.path.is_file():
            self._rows = json.loads(self.path.read_text(encoding="utf-8"))
        if self.private_path.is_file():
            self._private = json.loads(self.private_path.read_text(encoding="utf-8"))

    def _dump(self) -> None:
        self.path.write_text(json.dumps(self._rows, indent=2), encoding="utf-8")
        self.private_path.write_text(json.dumps(self._private, indent=2), encoding="utf-8")
