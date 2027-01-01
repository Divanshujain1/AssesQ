"""Owner: P3 - Variant proposal orchestration, review gates, and retest preparation."""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

from app.rewrite.citation_guard import resolve_indexed_citations
from app.rewrite.errors import RewriteError
from app.rewrite.rag_context import retrieve_rewrite_context
from app.rewrite.sandbox_bridge import verify_expected_outputs
from app.rewrite.schemas import RewriteRequest
from app.rewrite.service import get_rewrite_service
from app.rewrite.validate import is_parent_heading
from app.rewrite.variant_generator import generate_variant_text
from app.rewrite.variant_schemas import VariantBatch, VariantRecord, VariantRequest
from app.rewrite.variant_store import VariantStore
from app.rewrite.variant_validate import blocking_codes, freeze_inputs, validate_variant

APPROVED_SOURCE = {"approved"}
GRADING_MARKERS = ("answer key", "hidden test", "reference_solution", "expected_output")


class VariantService:
    def __init__(self, store: VariantStore | None = None) -> None:
        root = (os.environ.get("VARIANT_DATA_DIR") or "").strip()
        self.store = store or VariantStore(Path(root) if root else None)

    def generate(self, payload: VariantRequest | dict[str, Any]) -> VariantBatch:
        request = payload if isinstance(payload, VariantRequest) else VariantRequest(**payload)
        heading_probe = RewriteRequest(
            question_id=request.question_id,
            original_text=request.text,
            marks=request.marks,
            question_type=request.question_type,
            course_id=request.course_id,
            institution_id=request.institution_id,
            children_ids=request.children_ids,
        )
        if is_parent_heading(heading_probe) or (
            request.children_ids and request.text.strip().lower().startswith("answer the following")
        ):
            raise RewriteError("parent_heading", "Parent question headings are not variant sources.")
        if request.source_status not in APPROVED_SOURCE:
            raise RewriteError(
                "source_unapproved",
                "Variants can be generated only from a faculty-approved original or rewrite revision.",
            )
        if request.source_fingerprint != request.current_fingerprint:
            raise RewriteError("stale_source", "Source revision changed; stale variants cannot be generated.")
        approved_citations = list(request.citations)
        if request.source_kind == "rewrite" and request.rewrite_proposal_id:
            proposal = get_rewrite_service().require_approved(request.rewrite_proposal_id)
            if proposal.rewritten_text.strip() != request.text.strip():
                raise RewriteError(
                    "stale_source",
                    "Rewrite text no longer matches the approved revision.",
                )
            if proposal.source_fingerprint != request.source_fingerprint:
                raise RewriteError(
                    "stale_source",
                    "Rewrite source revision no longer matches the approved proposal.",
                )
            if proposal.citations:
                approved_citations = list(proposal.citations)

        live = retrieve_rewrite_context(
            course_id=request.course_id,
            institution_id=request.institution_id,
            query=request.text,
            actor_id=request.actor_id,
            actor_role="faculty",
        )
        if approved_citations:
            citations = resolve_indexed_citations(
                approved_citations,
                course_id=request.course_id,
                institution_id=request.institution_id,
            )
        else:
            citations = live
        retrieved_ids = {citation.chunk_id for citation in citations}

        accepted: list[VariantRecord] = []
        rejected: list[dict[str, Any]] = []
        seen_inputs: set[str] = set()
        version = self.store.next_version(request.question_id)

        for index in range(request.count):
            text, strategy, inputs, execution, model, prompt_version = generate_variant_text(
                request, index=index, citations=citations
            )
            verification: dict[str, Any] = {
                "status": "not_applicable",
                "execution": "not_applicable",
                "cases": [],
            }
            if request.question_type == "code":
                verification = verify_expected_outputs(
                    reference_solution=request.reference_solution,
                    language=request.language,
                    inputs=inputs,
                )
            record = VariantRecord(
                variant_id=f"var_{uuid.uuid4().hex[:10]}",
                question_id=request.question_id,
                revision=request.revision,
                variant_version=version + index,
                text=text,
                strategy=strategy,
                marks=request.marks,
                time_minutes=request.time_minutes,
                outcomes=list(request.outcomes),
                question_type=request.question_type,
                rubric=list(request.rubric),
                ai_policy=request.ai_policy,
                complexity=request.complexity,
                citations=citations[:3],
                inputs=inputs,
                status="needs_review",
                parent_id=request.parent_id,
                children_ids=list(request.children_ids),
                or_group=request.or_group,
                or_sibling_ids=list(request.or_sibling_ids),
                source_kind=request.source_kind,
                source_fingerprint=request.source_fingerprint,
                rewrite_proposal_id=request.rewrite_proposal_id,
                seed=request.seed,
                llm_execution=execution,  # type: ignore[arg-type]
                sandbox_execution=verification.get("execution") or "not_applicable",  # type: ignore[arg-type]
                verification_status=verification.get("status") or "not_applicable",  # type: ignore[arg-type]
                model=model,
                prompt_version=prompt_version,
            )
            warnings = validate_variant(
                request,
                record,
                accepted=accepted,
                retrieved_ids=retrieved_ids,
                seen_inputs=seen_inputs,
            )
            record = record.model_copy(update={"warnings": warnings})
            blocked = blocking_codes(warnings)
            if blocked:
                rejected.append({"text": text, "codes": sorted(blocked), "warnings": warnings})
                continue
            if request.question_type == "code":
                private_cases = []
                for case_index, case in enumerate(verification.get("cases") or []):
                    private_cases.append(
                        {
                            **case,
                            "visibility": "public_sample" if case_index == 0 else "hidden",
                        }
                    )
                self.store.store_private_cases(record.variant_id, private_cases)
                seen_inputs.update(freeze_inputs(inputs))
            accepted.append(record)

        if not accepted:
            raise RewriteError(
                "no_valid_variants",
                "No structurally valid variants were produced.",
                details={"rejected": rejected},
            )

        batch = VariantBatch(
            batch_id=f"vb_{uuid.uuid4().hex[:12]}",
            question_id=request.question_id,
            revision=request.revision,
            source_kind=request.source_kind,
            source_fingerprint=request.source_fingerprint,
            variants=accepted,
            rejected=rejected,
            status="needs_review",
            original_text=request.text,
            rewrite_proposal_id=request.rewrite_proposal_id,
        )
        self.store.upsert_batch(batch.as_dict())
        return batch

    def get(self, batch_id: str) -> VariantBatch:
        row = self.store.get_batch(batch_id)
        if row is None:
            raise RewriteError("unknown_batch", f"Variant batch {batch_id} was not found.")
        return VariantBatch(**row)

    def list_for_question(self, question_id: str) -> list[VariantBatch]:
        return [VariantBatch(**row) for row in self.store.list_for_question(question_id)]

    def _mark_batch_stale(self, batch: VariantBatch) -> VariantBatch:
        if batch.status == "stale" and all(item.status == "stale" for item in batch.variants):
            return batch
        variants = [item.model_copy(update={"status": "stale"}) for item in batch.variants]
        stale = batch.model_copy(update={"status": "stale", "variants": variants})
        self.store.upsert_batch(stale.as_dict())
        return stale

    def _assert_rewrite_source_current(self, batch: VariantBatch) -> None:
        if batch.source_kind != "rewrite" or not batch.rewrite_proposal_id:
            return
        proposal = get_rewrite_service().get(batch.rewrite_proposal_id)
        if proposal.status == "stale":
            self._mark_batch_stale(batch)
            raise RewriteError("stale_proposal", "Stale rewrite sources cannot be consumed by variants.")
        if proposal.status != "approved":
            raise RewriteError(
                "source_unapproved",
                "Rewrite revisions must be faculty-approved before variants are generated.",
            )

    def mark_dependent_stale(self, question_id: str, rewrite_proposal_ids: list[str]) -> list[VariantBatch]:
        wanted = set(rewrite_proposal_ids)
        updated: list[VariantBatch] = []
        for row in self.store.list_for_question(question_id):
            batch = VariantBatch(**row)
            if batch.rewrite_proposal_id in wanted:
                batch = self._mark_batch_stale(batch)
            updated.append(batch)
        return updated

    def refresh_staleness(self, question_id: str, current_fingerprint: str) -> list[VariantBatch]:
        updated: list[VariantBatch] = []
        for row in self.store.list_for_question(question_id):
            batch = VariantBatch(**row)
            if batch.source_fingerprint != current_fingerprint:
                batch = self._mark_batch_stale(batch)
            updated.append(batch)
        return updated

    def faculty_review(self, batch_id: str, *, actor_id: str, actor_role: str, decision: str) -> VariantBatch:
        if actor_role != "faculty":
            raise RewriteError("approval_forbidden", "Only faculty can approve or reject variants.")
        if not (actor_id or "").strip():
            raise RewriteError("invalid_actor", "Faculty actor_id is required.")
        batch = self.get(batch_id)
        self._assert_rewrite_source_current(batch)
        batch = self.get(batch_id)
        if batch.status == "stale" or any(item.status == "stale" for item in batch.variants):
            raise RewriteError("stale_proposal", "Stale variant batches cannot be approved.")
        if decision not in {"approved", "rejected"}:
            raise RewriteError("invalid_decision", "Decision must be approved or rejected.")
        if decision == "approved":
            blocked = [
                item.variant_id
                for item in batch.variants
                if item.question_type == "code" and item.verification_status in {"pending", "failed"}
            ]
            if blocked:
                raise RewriteError(
                    "verification_incomplete",
                    "Coding variants with pending or failed expected-output verification cannot be approved for student use.",
                    details={"variant_ids": blocked},
                )
        variants = [item.model_copy(update={"status": decision}) for item in batch.variants]
        updated = batch.model_copy(update={"status": decision, "approved_by": actor_id, "variants": variants})
        self.store.upsert_batch(updated.as_dict())
        return updated

    def student_records(self, batch_id: str) -> list[dict[str, Any]]:
        batch = self.get(batch_id)
        self._assert_rewrite_source_current(batch)
        batch = self.get(batch_id)
        if batch.status == "stale" or any(item.status == "stale" for item in batch.variants):
            raise RewriteError("stale_proposal", "Stale variants cannot be assigned.")
        if batch.status != "approved":
            raise RewriteError("variants_unapproved", "Unapproved variants cannot be allocated to students.")
        blocked = [
            item.variant_id
            for item in batch.variants
            if item.question_type == "code" and item.verification_status in {"pending", "failed"}
        ]
        if blocked:
            raise RewriteError(
                "verification_incomplete",
                "Coding variants with pending or failed expected-output verification cannot become student records.",
                details={"variant_ids": blocked},
            )
        records = [item.student_record() for item in batch.variants]
        blob = str(records).lower()
        if any(marker in blob for marker in GRADING_MARKERS):
            raise RewriteError("grading_leak", "Student-facing variant records must not include grading material.")
        return records

    def private_cases(self, variant_id: str) -> list[dict[str, Any]]:
        return self.store.get_private_cases(variant_id)

    def records_for_retest(self, batch_id: str) -> list[dict[str, Any]]:
        batch = self.get(batch_id)
        self._assert_rewrite_source_current(batch)
        batch = self.get(batch_id)
        if batch.status == "stale":
            raise RewriteError("stale_proposal", "Stale variants cannot be retested.")
        if batch.status != "approved":
            raise RewriteError("variants_unapproved", "P2 retesting requires faculty-approved variants.")
        return [item.retest_payload() for item in batch.variants]

    def publish(self, batch_id: str) -> None:
        raise RewriteError("publish_forbidden", "Publishing and allocating variants belong to P1.")

    def allocate(self, batch_id: str) -> None:
        raise RewriteError("allocate_forbidden", "Assigning variants to students belongs to P1.")


_SERVICE: VariantService | None = None


def get_variant_service() -> VariantService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = VariantService()
    return _SERVICE


def reset_variant_service() -> None:
    global _SERVICE
    _SERVICE = None
