"""Persistence boundary.

The default store is an in-memory repository so a clean checkout runs without
Postgres.  A production deployment can replace this object with SQLAlchemy or
Supabase without changing route contracts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from typing import Any


@dataclass
class Database:
    users: dict[str, dict[str, Any]] = field(default_factory=dict)
    courses: dict[str, dict[str, Any]] = field(default_factory=dict)
    enrolments: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    assignments: dict[str, dict[str, Any]] = field(default_factory=dict)
    questions: dict[str, dict[str, Any]] = field(default_factory=dict)
    submissions: dict[str, dict[str, Any]] = field(default_factory=dict)
    jobs: dict[str, dict[str, Any]] = field(default_factory=dict)
    audit_log: list[dict[str, Any]] = field(default_factory=list)
    grading_vault: dict[str, dict[str, Any]] = field(default_factory=dict)
    variant_assignments: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    lock: RLock = field(default_factory=RLock, repr=False)


db = Database()


def get_db() -> Database:
    return db


def reset_db() -> None:
    """Reset local state for tests; never used by production request handling."""
    global db
    db = Database()


def get_session() -> Database:
    return db
