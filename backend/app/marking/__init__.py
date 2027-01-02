"""Owner: P2 - Evidence-based submission marking and consistency check package."""

from app.marking.consistency_checker import check_consistency
from app.marking.evidence_marker import mark_submission_with_evidence, verify_quote_in_submission
from app.marking.injection_guard import detect_injection_flags, guard_submission
from app.marking.service import MarkingService, get_marking_service

__all__ = [
    "MarkingService",
    "check_consistency",
    "detect_injection_flags",
    "get_marking_service",
    "guard_submission",
    "mark_submission_with_evidence",
    "verify_quote_in_submission",
]
