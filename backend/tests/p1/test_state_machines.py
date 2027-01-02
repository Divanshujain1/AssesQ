"""Assignment/submission transitions and append-only audit tests."""

import pytest
from app.auth.schemas import User
from app.db.session import get_db, reset_db
from app.shared.contracts import AssignmentState, SubmissionState
from app.workflow.assignment_sm import transition as assignment_transition
from app.workflow.assignment_sm import validate_transition as validate_assignment
from app.workflow.submission_sm import transition as submission_transition
from app.workflow.submission_sm import validate_transition as validate_submission


def setup_function(): reset_db()


def test_assignment_valid_chain_and_allowed_skip():
    user = User(id="f1", role="faculty", institution_id="i1")
    get_db().assignments["a1"] = {"id": "a1", "state": "draft"}
    assignment_transition("a1", "indexed", user); assignment_transition("a1", "stress_tested", user)
    assignment_transition("a1", "approved", user)
    assert get_db().assignments["a1"]["state"] == "approved"
    assert len(get_db().audit_log) == 3


def test_illegal_transitions_are_rejected():
    with pytest.raises(ValueError): validate_assignment(AssignmentState.DRAFT, AssignmentState.APPROVED)
    with pytest.raises(ValueError): validate_submission(SubmissionState.SUBMITTED, SubmissionState.FINAL)


def test_submission_chain_is_audited():
    user = User(id="f1", role="faculty", institution_id="i1")
    get_db().submissions["s1"] = {"id": "s1", "state": "submitted"}
    for target in ("analysed", "viva", "challenge", "scored", "review", "final"):
        submission_transition("s1", target, user)
    assert get_db().submissions["s1"]["state"] == "final"
    assert len(get_db().audit_log) == 6
