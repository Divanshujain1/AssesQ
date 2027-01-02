"""Server-only grading vault.

The caller role is checked in this module, at the trust boundary, so a future
route cannot accidentally make a student-facing read safe by convention only.
"""

from __future__ import annotations
from typing import Any
from app.db.session import get_db
from app.workflow.audit import record

_FORBIDDEN = {"student", "rag", "faculty", "anon", "authenticated"}


def _read(question_id: str, caller_role: str) -> dict[str, Any]:
    if caller_role.lower() in _FORBIDDEN or caller_role not in {"system_grader", "system_sandbox"}:
        record("system", "vault_denied", "grading_vault", question_id, {"caller_role": caller_role})
        raise PermissionError("grading_vault is available only to server grading components")
    record("system", "vault_read", "grading_vault", question_id, {"caller_role": caller_role})
    return get_db().grading_vault.get(question_id, {})


def get_answer_key(question_id: str, caller_role: str = "system_grader") -> dict[str, Any]:
    return dict(_read(question_id, caller_role).get("answer_key", {}))


def get_hidden_tests(question_id: str, caller_role: str = "system_sandbox") -> list[Any]:
    return list(_read(question_id, caller_role).get("hidden_tests", []))


def put_grading_material(question_id: str, answer_key: dict[str, Any], hidden_tests: list[Any] | None = None) -> None:
    get_db().grading_vault[question_id] = {"answer_key": answer_key, "hidden_tests": hidden_tests or []}
