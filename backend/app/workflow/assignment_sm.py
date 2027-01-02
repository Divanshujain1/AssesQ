"""Server-side assignment lifecycle validation."""

from __future__ import annotations
from typing import Any
from app.core.errors import AppError
from app.db.session import get_db
from app.shared.contracts import AssignmentState
from app.workflow.audit import record

ALLOWED_TRANSITIONS = {
    AssignmentState.DRAFT: {AssignmentState.INDEXED},
    AssignmentState.INDEXED: {AssignmentState.STRESS_TESTED},
    AssignmentState.STRESS_TESTED: {AssignmentState.REWRITTEN, AssignmentState.APPROVED},
    AssignmentState.REWRITTEN: {AssignmentState.APPROVED},
    AssignmentState.APPROVED: {AssignmentState.PUBLISHED},
    AssignmentState.PUBLISHED: set(),
}


class InvalidAssignmentTransition(ValueError): pass


def can_transition(current: str | AssignmentState, target: str | AssignmentState) -> bool:
    return AssignmentState(target) in ALLOWED_TRANSITIONS.get(AssignmentState(current), set())


def validate_transition(current: str | AssignmentState, target: str | AssignmentState) -> None:
    if not can_transition(current, target):
        raise InvalidAssignmentTransition(f"Illegal assignment transition: {current} -> {target}.")


def transition(assignment_id: str, target_state: str | AssignmentState, actor: Any, reason: str | None = None) -> dict:
    assignment = get_db().assignments.get(assignment_id)
    if not assignment: raise AppError("assignment_not_found", "Assignment was not found.", 404)
    target = AssignmentState(target_state)
    validate_transition(assignment["state"], target)
    old = assignment["state"]
    assignment["state"] = target.value
    record(getattr(actor, "id", str(actor)), "state_transition", "assignment", assignment_id,
           {"from_state": old, "to_state": target.value, "reason": reason})
    return assignment
