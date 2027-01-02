"""FastAPI authentication dependencies."""

from __future__ import annotations

from fastapi import Depends, Header
from app.auth.jwt import decode_token
from app.auth.rbac import require_role
from app.auth.schemas import User
from app.core.config import settings
from app.core.errors import AppError


def get_current_user(authorization: str | None = Header(default=None)) -> User:
    if not authorization:
        if settings.auth_dev_mode:
            return User(id="dev-faculty", role="faculty", institution_id="dev-institution", course_ids=[])
        raise AppError("unauthorized", "Authentication is required.", 401)
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError("unauthorized", "Use a Bearer JWT authorization header.", 401)
    return decode_token(token)


def require_faculty(user: User = Depends(get_current_user)) -> User:
    return require_role(user, "faculty")


def require_student(user: User = Depends(get_current_user)) -> User:
    return require_role(user, "student")
