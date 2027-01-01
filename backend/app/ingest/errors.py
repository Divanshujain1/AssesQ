"""Owner: P3 - Explicit ingestion and extraction failures."""

from __future__ import annotations


class IngestError(Exception):
    """Raised when a document cannot be accepted, parsed, or indexed."""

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


class ExtractionError(IngestError):
    """Raised when Docling/OCR cannot produce usable text."""
