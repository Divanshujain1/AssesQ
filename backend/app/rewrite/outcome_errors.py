"""Owner: P3 - Outcome mapping and class-gap failures."""

from __future__ import annotations


class OutcomeError(Exception):
    def __init__(self, code: str, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

    def as_dict(self) -> dict:
        payload = {"code": self.code, "message": self.message}
        if self.details:
            payload["details"] = self.details
        return payload

    def as_envelope(self) -> dict:
        return {"error": self.as_dict()}
