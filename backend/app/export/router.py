"""Safe printable assignment export route."""

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from app.auth.dependencies import get_current_user
from app.auth.rbac import require_course
from app.auth.schemas import User
from app.core.errors import AppError
from app.db.session import get_db
from app.export.pdf_generator import generate_pdf

router = APIRouter(prefix="/api/v1", tags=["export"])


@router.get("/assignments/{assignment_id}/export.pdf")
def export_assignment(assignment_id: str, user: User = Depends(get_current_user)):
    assignment = get_db().assignments.get(assignment_id)
    if not assignment: raise AppError("assignment_not_found", "Assignment was not found.", 404)
    require_course(user, assignment["course_id"])
    if assignment["state"] not in {"approved", "published"}:
        raise AppError("assignment_not_exportable", "Only approved or published assignments can be exported.", 409)
    questions = [q for q in get_db().questions.values() if q["assignment_id"] == assignment_id]
    return Response(generate_pdf(assignment, questions), media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={assignment_id}.pdf"})
