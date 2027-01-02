"""Course, assignment, submission, approval, and review APIs."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user, require_faculty, require_student
from app.auth.rbac import require_course
from app.auth.schemas import User
from app.core.errors import AppError
from app.db.session import get_db
from app.shared.contracts import AiPolicy, AssignmentState, SubmissionState
from app.workflow.assignment_sm import transition as assignment_transition
from app.workflow.audit import record
from app.workflow.schemas import AssignmentCreate, CourseCreate, EnrolmentCreate, ReviewCreate
from app.workflow.submission_sm import transition as submission_transition

router = APIRouter(prefix="/api/v1", tags=["workflow"])


def _id(prefix: str) -> str: return f"{prefix}-{uuid.uuid4().hex[:12]}"
def _now() -> str: return datetime.now(timezone.utc).isoformat()


@router.post("/courses", status_code=201)
def create_course(payload: CourseCreate, user: User = Depends(require_faculty)):
    course = {"id": _id("course"), "name": payload.name, "code": payload.code,
              "owner_id": user.id, "institution_id": user.institution_id, "created_at": _now()}
    get_db().courses[course["id"]] = course
    record(user.id, "create", "course", course["id"], {})
    return course


@router.get("/courses")
def list_courses(user: User = Depends(get_current_user)):
    return {"courses": [c for c in get_db().courses.values() if c["institution_id"] == user.institution_id and
                         (c["owner_id"] == user.id or (user.id, c["id"]) in get_db().enrolments or c["id"] in user.course_ids)]}


@router.post("/courses/{course_id}/enrolments", status_code=201)
def enrol(course_id: str, payload: EnrolmentCreate, user: User = Depends(require_faculty)):
    require_course(user, course_id, faculty_owner=True)
    student = get_db().users.get(payload.student_id)
    if student and student.get("institution_id") != user.institution_id:
        raise AppError("forbidden", "Student belongs to another institution.", 403)
    enrolment = {"course_id": course_id, "student_id": payload.student_id, "created_at": _now()}
    get_db().enrolments[(payload.student_id, course_id)] = enrolment
    record(user.id, "enrol", "course", course_id, {"student_id": payload.student_id})
    return enrolment


@router.post("/assignments", status_code=201)
def create_assignment(payload: AssignmentCreate, user: User = Depends(require_faculty)):
    require_course(user, payload.course_id, faculty_owner=True)
    assignment_id = _id("assignment")
    assignment = {"id": assignment_id, "course_id": payload.course_id, "title": payload.title,
                  "description": payload.description, "ai_policy": payload.ai_policy.value,
                  "policy_details": payload.policy_details, "state": AssignmentState.DRAFT.value,
                  "rubric_version": 1, "created_by": user.id, "created_at": _now()}
    get_db().assignments[assignment_id] = assignment
    for item in payload.questions:
        qid = str(item.get("id") or _id("question"))
        get_db().questions[qid] = {**item, "id": qid, "assignment_id": assignment_id,
                                   "text": item.get("text", ""), "marks": item.get("marks", 1),
                                   "time_minutes": item.get("time_minutes", 20), "rubric": item.get("rubric", [])}
    record(user.id, "create", "assignment", assignment_id, {})
    return assignment


@router.get("/assignments")
def list_assignments(course_id: str | None = None, user: User = Depends(get_current_user)):
    values = [a for a in get_db().assignments.values() if a["course_id"] == course_id] if course_id else list(get_db().assignments.values())
    values = [a for a in values if require_course(user, a["course_id"], faculty_owner=False) is not None]
    return {"assignments": values}


@router.get("/assignments/{assignment_id}")
def get_assignment(assignment_id: str, user: User = Depends(get_current_user)):
    assignment = get_db().assignments.get(assignment_id)
    if not assignment: raise AppError("assignment_not_found", "Assignment was not found.", 404)
    require_course(user, assignment["course_id"])
    return {**assignment, "questions": [q for q in get_db().questions.values() if q["assignment_id"] == assignment_id]}


@router.post("/assignments/{assignment_id}/approve")
def approve_assignment(assignment_id: str, user: User = Depends(require_faculty)):
    assignment = get_db().assignments.get(assignment_id)
    if not assignment: raise AppError("assignment_not_found", "Assignment was not found.", 404)
    require_course(user, assignment["course_id"], faculty_owner=True)
    result = assignment_transition(assignment_id, AssignmentState.APPROVED, user, "faculty approval")
    result["approved_by"], result["approved_at"] = user.id, _now()
    return result


@router.post("/assignments/{assignment_id}/publish")
def publish_assignment(assignment_id: str, user: User = Depends(require_faculty)):
    assignment = get_db().assignments.get(assignment_id)
    if not assignment: raise AppError("assignment_not_found", "Assignment was not found.", 404)
    require_course(user, assignment["course_id"], faculty_owner=True)
    result = assignment_transition(assignment_id, AssignmentState.PUBLISHED, user, "faculty publication")
    students = [sid for (sid, cid) in get_db().enrolments if cid == assignment["course_id"]]
    for index, student_id in enumerate(sorted(students)):
        get_db().variant_assignments[(assignment_id, student_id)] = {"assignment_id": assignment_id, "student_id": student_id,
                                                                      "variant_id": f"variant-{index % max(1, len(students)) + 1}"}
    return {**result, "assigned_students": len(students)}


@router.post("/assignments/{assignment_id}/submissions", status_code=201)
def create_submission(assignment_id: str, body: dict, user: User = Depends(require_student)):
    assignment = get_db().assignments.get(assignment_id)
    if not assignment: raise AppError("assignment_not_found", "Assignment was not found.", 404)
    require_course(user, assignment["course_id"])
    if assignment["state"] != AssignmentState.PUBLISHED.value:
        raise AppError("assignment_not_published", "Submissions require a published assignment.", 409)
    assigned = get_db().variant_assignments.get((assignment_id, user.id))
    if not assigned and get_db().variant_assignments:
        raise AppError("variant_not_assigned", "This student is not assigned a variant.", 403)
    prior = [s for s in get_db().submissions.values() if s["assignment_id"] == assignment_id and s["student_id"] == user.id]
    submission = {"id": _id("submission"), "assignment_id": assignment_id, "student_id": user.id,
                  "variant_id": body.get("variant_id") or (assigned or {}).get("variant_id"), "version": len(prior) + 1,
                  "submitted_at": _now(), "ai_disclosure": body.get("ai_disclosure", {}),
                  "artifact_refs": body.get("artifact_refs", []), "content": body.get("content", ""),
                  "state": SubmissionState.SUBMITTED.value}
    get_db().submissions[submission["id"]] = submission
    record(user.id, "create", "submission", submission["id"], {"version": submission["version"]})
    return submission


@router.post("/submissions/{submission_id}/review")
def review_submission(submission_id: str, payload: ReviewCreate, user: User = Depends(require_faculty)):
    submission = get_db().submissions.get(submission_id)
    if not submission: raise AppError("submission_not_found", "Submission was not found.", 404)
    assignment = get_db().assignments.get(submission["assignment_id"])
    require_course(user, assignment["course_id"], faculty_owner=True)
    if payload.faculty_score is not None and not (payload.override_reason or "").strip():
        raise AppError("override_reason_required", "A faculty override requires override_reason.", 400)
    # P2/P4 may have written a score without owning P1's submission store.  The
    # bridge records that external score as scored before the review transition.
    if submission["state"] == SubmissionState.SUBMITTED.value:
        submission["state"] = SubmissionState.SCORED.value
        record(user.id, "external_score", "submission", submission_id, {})
    if submission["state"] == SubmissionState.SCORED.value:
        submission_transition(submission_id, SubmissionState.REVIEW, user, "faculty review")
    if submission["state"] == SubmissionState.REVIEW.value:
        submission_transition(submission_id, SubmissionState.FINAL, user, "faculty finalization")
    if payload.faculty_score is not None:
        submission["faculty_override_score"] = payload.faculty_score
        submission["override_reason"] = payload.override_reason
        record(user.id, "override", "submission", submission_id, {"score": payload.faculty_score, "reason": payload.override_reason})
    submission["review_notes"] = payload.notes
    return submission
