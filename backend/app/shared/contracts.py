"""Small, dependency-light contracts shared by every backend phase."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class AssignmentState(str, Enum):
    DRAFT = "draft"
    INDEXED = "indexed"
    STRESS_TESTED = "stress_tested"
    REWRITTEN = "rewritten"
    APPROVED = "approved"
    PUBLISHED = "published"


class SubmissionState(str, Enum):
    SUBMITTED = "submitted"
    ANALYSED = "analysed"
    VIVA = "viva"
    CHALLENGE = "challenge"
    SCORED = "scored"
    REVIEW = "review"
    FINAL = "final"


class AiPolicy(str, Enum):
    PROHIBIT = "prohibit"
    ASSISTED = "assisted"
    NATIVE = "native"


class QuestionRecord(BaseModel):
    id: str
    text: str
    marks: float = Field(gt=0)
    time_minutes: int = Field(default=20, gt=0)
    outcomes: list[str] = Field(default_factory=list)
    type: Literal["code", "written", "design"] = "written"
    rubric: list[dict[str, Any]] = Field(default_factory=list)


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
