"""Server-side submission lifecycle validation."""

from __future__ import annotations
from typing import Any
from app.core.errors import AppError
from app.db.session import get_db
from app.shared.contracts import SubmissionState
from app.workflow.audit import record

ALLOWED_TRANSITIONS = {
    SubmissionState.SUBMITTED: {SubmissionState.ANALYSED},
    SubmissionState.ANALYSED: {SubmissionState.VIVA},
    SubmissionState.VIVA: {SubmissionState.CHALLENGE},
    SubmissionState.CHALLENGE: {SubmissionState.SCORED},
    SubmissionState.SCORED: {SubmissionState.REVIEW},
    SubmissionState.REVIEW: {SubmissionState.FINAL},
    SubmissionState.FINAL: set(),
}


class InvalidSubmissionTransition(ValueError): pass


def can_transition(current: str | SubmissionState, target: str | SubmissionState) -> bool:
    return SubmissionState(target) in ALLOWED_TRANSITIONS.get(SubmissionState(current), set())


def validate_transition(current: str | SubmissionState, target: str | SubmissionState) -> None:
    if not can_transition(current, target):
        raise InvalidSubmissionTransition(f"Illegal submission transition: {current} -> {target}.")


def transition(submission_id: str, target_state: str | SubmissionState, actor: Any, reason: str | None = None) -> dict:
    submission = get_db().submissions.get(submission_id)
    if not submission: raise AppError("submission_not_found", "Submission was not found.", 404)
    target = SubmissionState(target_state)
    validate_transition(submission["state"], target)
    old = submission["state"]
    submission["state"] = target.value
    record(getattr(actor, "id", str(actor)), "state_transition", "submission", submission_id,
           {"from_state": old, "to_state": target.value, "reason": reason})
    return submission
