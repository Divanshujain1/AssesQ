"""HTTP schemas for P1 lifecycle endpoints."""

from __future__ import annotations
from typing import Any
from pydantic import BaseModel, Field
from app.shared.contracts import AiPolicy


class CourseCreate(BaseModel):
    name: str = Field(min_length=1)
    code: str = Field(min_length=1)


class EnrolmentCreate(BaseModel):
    student_id: str = Field(min_length=1)


class AssignmentCreate(BaseModel):
    course_id: str
    title: str = Field(min_length=1)
    description: str = ""
    ai_policy: AiPolicy = AiPolicy.ASSISTED
    policy_details: dict[str, Any] = Field(default_factory=dict)
    questions: list[dict[str, Any]] = Field(default_factory=list)


class ReviewCreate(BaseModel):
    faculty_score: float | None = None
    override_reason: str | None = None
    notes: str = ""
