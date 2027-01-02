"""Server-side role and course-scope guards."""

from __future__ import annotations
from app.auth.schemas import User
from app.core.errors import AppError
from app.db.session import get_db


def require_role(user: User, role: str) -> User:
    if user.role != role:
        raise AppError("forbidden", "This action requires a different role.", 403)
    return user


def has_course_access(user: User, course_id: str, *, faculty_owner: bool = False) -> bool:
    course = get_db().courses.get(course_id)
    if not course or course.get("institution_id") != user.institution_id:
        return False
    if user.role == "faculty":
        return not faculty_owner or course.get("owner_id") == user.id
    return (user.id, course_id) in get_db().enrolments or course_id in user.course_ids


def require_course(user: User, course_id: str, *, faculty_owner: bool = False) -> User:
    if not has_course_access(user, course_id, faculty_owner=faculty_owner):
        raise AppError("forbidden", "You do not have access to this course.", 403)
    return user
