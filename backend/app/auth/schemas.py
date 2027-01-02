"""Authenticated principal schemas."""

from __future__ import annotations
from pydantic import BaseModel, Field


class User(BaseModel):
    id: str
    role: str
    institution_id: str
    course_ids: list[str] = Field(default_factory=list)
    email: str | None = None

    def as_dict(self) -> dict:
        return self.model_dump()
