"""Owner: P3 - Authorize retrieval from a trusted principal, not a raw course_id.

P1 still owns JWT/RBAC. Until those helpers exist, this module accepts a
principal object and an optional checker. Tests inject enrolments here.
When P1 ships course guards, call set_course_access_checker() from the
router instead of trusting a client-supplied course_id.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable


@dataclass(frozen=True)
class RagPrincipal:
    user_id: str
    role: str
    institution_id: str
    course_ids: tuple[str, ...]


Checker = Callable[[RagPrincipal, str], bool]


def _default_checker(principal: RagPrincipal, course_id: str) -> bool:
    if not principal.user_id or not principal.institution_id:
        return False
    return course_id in principal.course_ids


_CHECKER: Checker = _default_checker


def set_course_access_checker(checker: Checker | None) -> None:
    global _CHECKER
    _CHECKER = checker or _default_checker


def principal_from_mapping(payload: dict) -> RagPrincipal:
    courses: Iterable[str] = payload.get("course_ids") or ()
    return RagPrincipal(
        user_id=str(payload.get("user_id") or ""),
        role=str(payload.get("role") or ""),
        institution_id=str(payload.get("institution_id") or ""),
        course_ids=tuple(str(course) for course in courses),
    )


def assert_course_access(principal: RagPrincipal, course_id: str) -> None:
    course = (course_id or "").strip()
    if not course:
        raise PermissionError("course_id is required")
    if not _CHECKER(principal, course):
        raise PermissionError(
            f"User {principal.user_id!r} cannot retrieve course {course!r}"
        )
