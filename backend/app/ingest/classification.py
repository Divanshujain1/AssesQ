"""Owner: P3 - Faculty/server-confirmed document classification. LLM labels are advisory only."""

from __future__ import annotations

from pathlib import Path

from app.ingest.config import (
    DOCUMENT_KINDS,
    FILENAME_KIND_HINTS,
    GRADING_KINDS,
    INDEXABLE_KINDS,
    NEVER_AUTO_INDEX_KINDS,
    TRUSTED_CONFIRMATION_SOURCES,
)
from app.ingest.errors import IngestError
from app.ingest.schemas import ClassificationDecision


def suggest_kind_from_filename(filename: str) -> str | None:
    """Heuristic hint for faculty review. Never used as the security classifier."""
    stem = Path(filename).name.lower()
    for needle, kind in FILENAME_KIND_HINTS:
        if needle in stem:
            return kind
    return None


def confirm_classification(
    *,
    declared_kind: str | None,
    confirmed: bool,
    confirmed_by: str | None,
    confirmation_source: str | None,
    filename: str,
    destination: str | None = None,
) -> ClassificationDecision:
    suggested = suggest_kind_from_filename(filename)
    source = (confirmation_source or "").strip().lower()
    actor = (confirmed_by or "").strip()
    kind = (declared_kind or "").strip().lower()

    if destination == "grading_vault":
        if kind not in GRADING_KINDS:
            raise IngestError(
                "classification_policy",
                "Grading-vault uploads must be declared as answer_key or hidden_tests.",
                details={"declared_kind": declared_kind, "destination": destination},
            )
        return ClassificationDecision(
            declared_kind=kind,
            confirmed_kind=kind,
            confirmation_source="server_policy",
            confirmed_by=actor or "server_policy",
            suggested_kind=suggested,
            index_allowed=False,
            reason="Server policy keeps grading-vault material out of both RAG indexes.",
        )

    if kind and kind not in DOCUMENT_KINDS:
        raise IngestError(
            "invalid_classification",
            f"Unknown document kind {declared_kind!r}.",
            details={"allowed": sorted(DOCUMENT_KINDS)},
        )

    if source and source not in TRUSTED_CONFIRMATION_SOURCES:
        raise IngestError(
            "untrusted_classification",
            "Document classification must be confirmed by faculty input or server-side policy.",
            details={
                "confirmation_source": confirmation_source,
                "confirmed": confirmed,
                "suggested_kind": suggested,
            },
        )

    if not kind or not confirmed or source not in TRUSTED_CONFIRMATION_SOURCES or not actor:
        return ClassificationDecision(
            declared_kind=kind,
            confirmed_kind="",
            confirmation_source=source,
            confirmed_by=actor,
            suggested_kind=suggested,
            index_allowed=False,
            reason="Classification is awaiting trusted faculty or server-side confirmation.",
        )

    if suggested in GRADING_KINDS and kind in INDEXABLE_KINDS:
        raise IngestError(
            "classification_policy",
            "Filename indicates grading material. Faculty must reclassify it explicitly; it will not be indexed as academic material.",
            details={"filename": filename, "suggested_kind": suggested, "declared_kind": kind},
        )

    if kind in GRADING_KINDS:
        return ClassificationDecision(
            declared_kind=kind,
            confirmed_kind=kind,
            confirmation_source=source,
            confirmed_by=actor,
            suggested_kind=suggested,
            index_allowed=False,
            reason="Answer keys and hidden tests are never indexed.",
        )

    if kind == "question_paper":
        return ClassificationDecision(
            declared_kind=kind,
            confirmed_kind=kind,
            confirmation_source=source,
            confirmed_by=actor,
            suggested_kind=suggested,
            index_allowed=False,
            reason="Question papers are parsed and stored, but not automatically indexed.",
        )

    index_allowed = kind in INDEXABLE_KINDS
    return ClassificationDecision(
        declared_kind=kind,
        confirmed_kind=kind,
        confirmation_source=source,
        confirmed_by=actor,
        suggested_kind=suggested,
        index_allowed=index_allowed,
        reason="Approved academic material may be indexed."
        if index_allowed
        else "Document kind is not approved for RAG indexing.",
    )


def is_indexable_kind(kind: str | None) -> bool:
    return str(kind or "").strip().lower() in INDEXABLE_KINDS


def is_never_auto_indexed(kind: str | None) -> bool:
    return str(kind or "").strip().lower() in NEVER_AUTO_INDEX_KINDS
