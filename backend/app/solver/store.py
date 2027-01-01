"""Owner: P2 - Local JSON store for solver reports and job states.

Follows the exact same stand-in pattern P3 uses (`backend/data/...`, gitignored)
so P2 runs completely standalone today and swaps cleanly to P1's Postgres
`solver_runs` / `jobs` tables when P1 completes migrations.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.solver.schemas import VulnerabilityReport


class LocalSolverStore:
    """Thread-safe local JSON persistence for assignment vulnerability reports."""

    def __init__(self, data_dir: str | Path = "backend/data/solver") -> None:
        self._dir = Path(data_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._reports_file = self._dir / "reports.json"
        self._jobs_file = self._dir / "jobs.json"

    def _read_json(self, path: Path) -> dict[str, Any]:
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    def save_report(self, assignment_id: str, report: VulnerabilityReport) -> None:
        with self._lock:
            data = self._read_json(self._reports_file)
            data[assignment_id] = report.model_dump(mode="json")
            self._write_json(self._reports_file, data)

    def get_report(self, assignment_id: str) -> VulnerabilityReport | None:
        with self._lock:
            data = self._read_json(self._reports_file)
            raw = data.get(assignment_id)
            if not raw:
                return None
            return VulnerabilityReport.model_validate(raw)

    def save_job(self, job_id: str, payload: dict[str, Any]) -> None:
        with self._lock:
            data = self._read_json(self._jobs_file)
            data[job_id] = payload
            self._write_json(self._jobs_file, data)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            data = self._read_json(self._jobs_file)
            raw = data.get(job_id)
            return dict(raw) if isinstance(raw, dict) else None
