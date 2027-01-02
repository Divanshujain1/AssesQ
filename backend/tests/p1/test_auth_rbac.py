"""JWT and cross-course/role isolation tests."""

import pytest
from app.auth.jwt import create_dev_token, decode_token
from app.auth.rbac import require_course, require_role
from app.auth.schemas import User
from app.core.errors import AppError
from app.db.session import get_db, reset_db


def setup_function(): reset_db()


def test_missing_and_bad_jwt_are_rejected():
    from app.auth.dependencies import get_current_user
    with pytest.raises(AppError) as missing: get_current_user(None)
    assert missing.value.status_code == 401
    with pytest.raises(AppError): get_current_user("Bearer not-a-jwt")


def test_valid_jwt_and_role_course_scope():
    token = create_dev_token({"sub": "faculty-1", "role": "faculty", "institution_id": "inst-1", "course_ids": []})
    user = decode_token(token)
    assert user.id == "faculty-1"
    with pytest.raises(AppError): require_role(user, "student")
    get_db().courses["c1"] = {"id": "c1", "owner_id": "faculty-1", "institution_id": "inst-1"}
    assert require_course(user, "c1", faculty_owner=True).id == "faculty-1"
    with pytest.raises(AppError): require_course(User(id="f", role="faculty", institution_id="other"), "c1")


def test_student_cannot_use_peer_or_other_course_scope():
    get_db().courses["c1"] = {"id": "c1", "owner_id": "faculty-1", "institution_id": "inst-1"}
    get_db().enrolments[("student-1", "c1")] = {"student_id": "student-1", "course_id": "c1"}
    student = User(id="student-1", role="student", institution_id="inst-1")
    assert require_course(student, "c1").id == "student-1"
    with pytest.raises(AppError): require_course(student, "c2")
