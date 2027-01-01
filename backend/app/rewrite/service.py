"""Owner: P3 - Rewrite proposal orchestration, versioning, and faculty review gate."""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

from app.rewrite.errors import RewriteError
from app.rewrite.p2_bridge import consume_vulnerability_report
from app.rewrite.rag_context import retrieve_rewrite_context
from app.rewrite.rewriter import generate_rewrite
from app.rewrite.schemas import RewriteProposal, RewriteRequest
from app.rewrite.store import RewriteStore
from app.rewrite.validate import (
    contains_injection,
    fingerprint_question,
    has_blocking_warnings,
    is_parent_heading,
    validate_rewrite,
)


class RewriteService:
    def __init__(self, store: RewriteStore | None = None) -> None:
        root = (os.environ.get("REWRITE_DATA_DIR") or "").strip()
        self.store = store or RewriteStore(Path(root) if root else None)

    def propose(self, payload: RewriteRequest | dict[str, Any]) -> RewriteProposal:
        request = payload if isinstance(payload, RewriteRequest) else RewriteRequest(**payload)
        if is_parent_heading(request):
            raise RewriteError(
                "parent_heading",
                "Parent question headings are not assessable rewrite targets.",
                details={"question_id": request.question_id, "children_ids": request.children_ids},
            )
        if request.actor_role == "agent" and request.actor_id:
            # Agents may request a proposal, but cannot approve it later.
            pass

        report = consume_vulnerability_report(request.vulnerability_report)
        request = request.model_copy(update={"vulnerability_report": report})
        query = " ".join(
            part
            for part in [request.original_text, " ".join(request.outcomes), request.question_type]
            if part
        )
        citations = retrieve_rewrite_context(
            course_id=request.course_id,
            institution_id=request.institution_id,
            query=query,
            actor_id=request.actor_id,
            actor_role="faculty" if request.actor_role == "agent" else request.actor_role,
        )
        if contains_injection(request.original_text) or any(contains_injection(citation.text) for citation in citations):
            raise RewriteError(
                "prompt_injection",
                "Rewrite rejected suspicious instruction markers in the question or retrieved course material.",
                details={"faculty_review_required": True},
            )
        report_summary = (
            f"source={report.source} mock={report.labelled_mock} "
            f"R={report.resilience_score} band={report.vulnerability_band}"
        )
        output, strategy, model, prompt_version, execution = generate_rewrite(
            request, citations, report_summary
        )
        warnings = validate_rewrite(request, output, citations)
        if has_blocking_warnings(warnings):
            raise RewriteError(
                "rewrite_invalid",
                "Rewrite proposal failed deterministic constraint or citation checks.",
                details={"warnings": warnings},
            )

        cited = [citation for citation in citations if citation.chunk_id in set(output.citation_chunk_ids)]
        fingerprint = fingerprint_question(request.model_dump())
        proposal = RewriteProposal(
            proposal_id=f"rw_{uuid.uuid4().hex[:12]}",
            question_id=request.question_id,
            revision=request.revision,
            original_text=request.original_text,
            rewritten_text=output.rewritten_text,
            strategy=strategy,
            reason=output.reason,
            marks=request.marks,
            time_minutes=request.time_minutes,
            outcomes=list(request.outcomes),
            question_type=request.question_type,
            citations=cited,
            warnings=warnings,
            rewrite_version=self.store.next_version(request.question_id),
            status="needs_review",
            model=model,
            prompt_version=prompt_version,
            llm_execution=execution,  # type: ignore[arg-type]
            source_fingerprint=fingerprint,
            parent_id=request.parent_id,
            or_group=request.or_group,
            or_sibling_ids=list(request.or_sibling_ids),
            vulnerability_report=report,
            course_id=request.course_id,
            institution_id=request.institution_id,
        )
        self.store.upsert(proposal.as_dict())
        return proposal

    def get(self, proposal_id: str) -> RewriteProposal:
        row = self.store.get(proposal_id)
        if row is None:
            raise RewriteError("unknown_proposal", f"Proposal {proposal_id} was not found.")
        return RewriteProposal(**row)

    def list_versions(self, question_id: str) -> list[RewriteProposal]:
        return [RewriteProposal(**row) for row in self.store.list_for_question(question_id)]

    def refresh_staleness(self, question_id: str, current: dict[str, Any]) -> list[RewriteProposal]:
        fingerprint = fingerprint_question(current)
        updated: list[RewriteProposal] = []
        stale_ids: list[str] = []
        for proposal in self.list_versions(question_id):
            if proposal.source_fingerprint != fingerprint and proposal.status != "stale":
                proposal = proposal.model_copy(update={"status": "stale"})
                self.store.upsert(proposal.as_dict())
                stale_ids.append(proposal.proposal_id)
            updated.append(proposal)
        if stale_ids:
            from app.rewrite.variant_service import get_variant_service

            get_variant_service().mark_dependent_stale(question_id, stale_ids)
        return updated

    def require_approved(self, proposal_id: str) -> RewriteProposal:
        proposal = self.get(proposal_id)
        if proposal.status == "stale":
            raise RewriteError("stale_proposal", "Stale rewrite proposals cannot be consumed.")
        if proposal.status != "approved":
            raise RewriteError(
                "source_unapproved",
                "Rewrite revisions must be faculty-approved before variants are generated.",
            )
        return proposal

    def faculty_review(
        self,
        proposal_id: str,
        *,
        actor_id: str,
        actor_role: str,
        decision: str,
    ) -> RewriteProposal:
        if actor_role != "faculty":
            raise RewriteError(
                "approval_forbidden",
                "Only faculty can approve or reject a rewrite proposal.",
            )
        if not (actor_id or "").strip():
            raise RewriteError("invalid_actor", "Faculty actor_id is required.")
        proposal = self.get(proposal_id)
        if proposal.status == "stale":
            raise RewriteError("stale_proposal", "Stale proposals cannot be approved.")
        if decision not in {"approved", "rejected"}:
            raise RewriteError("invalid_decision", "Decision must be approved or rejected.")
        # Approval records faculty review only. Publishing remains a P1 assignment transition.
        updated = proposal.model_copy(update={"status": decision, "approved_by": actor_id})
        self.store.upsert(updated.as_dict())
        return updated

    def publish(self, proposal_id: str, *, actor_role: str) -> None:
        raise RewriteError(
            "publish_forbidden",
            "Rewrite proposals cannot be published from the rewrite service.",
            details={"proposal_id": proposal_id, "actor_role": actor_role},
        )


_SERVICE: RewriteService | None = None


def get_rewrite_service() -> RewriteService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = RewriteService()
    return _SERVICE


def reset_rewrite_service() -> None:
    global _SERVICE
    _SERVICE = None
