"""Owner: P3 - Faculty-confirmed outcome mapping and indicative class-gap analytics."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.rag.access import RagPrincipal, assert_course_access
from app.rewrite.attainment import (
    ASSUMPTIONS,
    FORMULAS,
    aggregate_program_outcome,
    co_attainment,
    mapping_weight,
    validate_max_score,
    validate_score,
)
from app.rewrite.outcome_errors import OutcomeError
from app.rewrite.outcome_mapper import retrieve_mapping_citations, suggest_course_outcomes
from app.rewrite.outcome_schemas import (
    CourseOutcome,
    EvidenceRecord,
    GapReport,
    MappingSuggestion,
    ProgramMappingSet,
    QuestionRef,
)
from app.rewrite.outcome_store import OutcomeStore
from app.rewrite.rag_context import retrieve_rewrite_context


def _merge_program_rows(artifact: dict[str, Any], competency: dict[str, Any]) -> dict[str, Any]:
    coverage_source = competency if competency.get("coverage_status") != "unavailable" else artifact
    if (
        artifact.get("coverage_status") == "partial"
        or competency.get("coverage_status") == "partial"
    ):
        coverage_status = "partial"
    elif (
        artifact.get("coverage_status") == "complete"
        and competency.get("coverage_status") == "complete"
    ):
        coverage_status = "complete"
    elif artifact.get("coverage_status") == "unavailable" and competency.get("coverage_status") == "unavailable":
        coverage_status = "unavailable"
    else:
        coverage_status = coverage_source.get("coverage_status") or "unavailable"
    return {
        **artifact,
        "artifact_attainment": artifact["artifact_attainment"],
        "competency_attainment": competency["competency_attainment"],
        "artifact_denominator": artifact["artifact_denominator"],
        "competency_denominator": competency["competency_denominator"],
        "missing_artifact_count": artifact.get("missing_artifact_count") or 0,
        "missing_competency_count": competency.get("missing_competency_count") or 0,
        "available_cos": list(coverage_source.get("available_cos") or []),
        "missing_cos": list(coverage_source.get("missing_cos") or []),
        "mapped_weight": coverage_source.get("mapped_weight"),
        "available_weight": coverage_source.get("available_weight"),
        "mapped_weight_coverage": coverage_source.get("mapped_weight_coverage"),
        "coverage": coverage_source.get("coverage"),
        "coverage_status": coverage_status,
        "band": "unavailable" if coverage_status == "unavailable" else coverage_source.get("band") or "meets",
    }


class GapService:
    def __init__(self, store: OutcomeStore | None = None) -> None:
        root = (os.environ.get("OUTCOME_DATA_DIR") or "").strip()
        self.store = store or OutcomeStore(Path(root) if root else None)
        self.questions: dict[str, list[dict[str, Any]]] = {}

    def _assert_faculty(
        self,
        *,
        course_id: str,
        institution_id: str,
        actor_id: str,
        actor_role: str,
        principal: RagPrincipal | None = None,
    ) -> None:
        if actor_role != "faculty":
            raise OutcomeError("faculty_required", "Outcome mapping and gap analytics require a faculty actor.")
        identity = principal or RagPrincipal(
            user_id=actor_id or "faculty",
            role=actor_role,
            institution_id=institution_id,
            course_ids=(course_id,),
        )
        if identity.institution_id != institution_id:
            raise OutcomeError("institution_forbidden", "Institution boundary check failed.")
        try:
            assert_course_access(identity, course_id)
        except PermissionError as exc:
            raise OutcomeError("course_forbidden", str(exc)) from exc

    def register_course_outcomes(
        self,
        *,
        course_id: str,
        institution_id: str,
        outcomes: list[dict[str, Any] | CourseOutcome],
        actor_id: str,
        actor_role: str,
    ) -> list[dict[str, Any]]:
        self._assert_faculty(
            course_id=course_id,
            institution_id=institution_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        rows = []
        for item in outcomes:
            parsed = item if isinstance(item, CourseOutcome) else CourseOutcome(**item)
            if not parsed.approved:
                continue
            rows.append(parsed.model_dump())
        if not rows:
            raise OutcomeError("no_approved_outcomes", "At least one faculty-approved course outcome is required.")
        self.store.put_course_outcomes(institution_id, course_id, rows)
        return rows

    def register_questions(self, course_id: str, institution_id: str, questions: list[dict[str, Any]]) -> None:
        parsed = []
        for item in questions:
            payload = dict(item)
            payload.setdefault("course_id", course_id)
            payload.setdefault("institution_id", institution_id)
            if payload["course_id"] != course_id or payload["institution_id"] != institution_id:
                raise OutcomeError("course_forbidden", "Question records must stay inside the requested course.")
            parsed.append(QuestionRef(**payload).model_dump())
        self.questions[f"{institution_id}::{course_id}"] = parsed

    def suggest_mapping(
        self,
        question: dict[str, Any] | QuestionRef,
        *,
        actor_id: str,
        actor_role: str = "faculty",
    ) -> MappingSuggestion:
        record = question if isinstance(question, QuestionRef) else QuestionRef(**question)
        self._assert_faculty(
            course_id=record.course_id,
            institution_id=record.institution_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        approved = self.store.get_course_outcomes(record.institution_id, record.course_id)
        if not approved:
            raise OutcomeError("no_approved_outcomes", "Register faculty-approved course outcomes before mapping.")
        citations = retrieve_mapping_citations(
            course_id=record.course_id,
            institution_id=record.institution_id,
            query=record.text,
            actor_id=actor_id,
        )
        suggested, evidence, execution = suggest_course_outcomes(
            question_text=record.text,
            approved_outcomes=approved,
            citations=citations,
            declared_outcomes=record.outcomes,
        )
        existing = self.store.get_question_map(record.institution_id, record.course_id, record.question_id)
        version = int((existing or {}).get("mapping_version") or 0) + 1
        suggestion = MappingSuggestion(
            question_id=record.question_id,
            course_id=record.course_id,
            institution_id=record.institution_id,
            suggested_cos=suggested,
            evidence=evidence,
            citations=citations,
            status="suggested",
            mapping_version=version,
            llm_execution=execution,  # type: ignore[arg-type]
        )
        self.store.put_question_map(
            record.institution_id, record.course_id, record.question_id, suggestion.model_dump()
        )
        return suggestion

    def confirm_mapping(
        self,
        *,
        course_id: str,
        institution_id: str,
        question_id: str,
        co_ids: list[str],
        actor_id: str,
        actor_role: str,
        decision: str = "confirmed",
    ) -> MappingSuggestion:
        self._assert_faculty(
            course_id=course_id,
            institution_id=institution_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        approved_ids = {
            item["co_id"] for item in self.store.get_course_outcomes(institution_id, course_id) if item.get("approved")
        }
        unknown = [co_id for co_id in co_ids if co_id not in approved_ids]
        if unknown:
            raise OutcomeError(
                "invented_outcome",
                "Confirmed mappings may use only faculty-approved course outcomes.",
                details={"co_ids": unknown},
            )
        current = self.store.get_question_map(institution_id, course_id, question_id)
        if current is None:
            raise OutcomeError("unknown_mapping", f"No suggested mapping exists for {question_id}.")
        if decision not in {"confirmed", "rejected"}:
            raise OutcomeError("invalid_decision", "Decision must be confirmed or rejected.")
        current["status"] = decision
        current["confirmed_cos"] = list(co_ids) if decision == "confirmed" else []
        current["confirmed_by"] = actor_id
        current["mapping_version"] = int(current.get("mapping_version") or 1) + 1
        self.store.put_question_map(institution_id, course_id, question_id, current)
        return MappingSuggestion(**current)

    def register_program_map(
        self,
        payload: dict[str, Any] | ProgramMappingSet,
        *,
        actor_id: str,
        actor_role: str,
    ) -> ProgramMappingSet:
        data = payload.model_dump() if isinstance(payload, ProgramMappingSet) else dict(payload)
        course_id = data["course_id"]
        institution_id = data["institution_id"]
        self._assert_faculty(
            course_id=course_id,
            institution_id=institution_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        approved_ids = {item["co_id"] for item in self.store.get_course_outcomes(institution_id, course_id)}
        entries = data.get("entries") or []
        if not entries:
            raise OutcomeError("missing_program_map", "Institution-approved CO-PO/PSO mappings must be supplied.")
        cleaned = []
        for entry in entries:
            co_id = entry.get("co_id")
            if co_id not in approved_ids:
                raise OutcomeError(
                    "invented_outcome",
                    "Program maps may reference only faculty-approved course outcomes.",
                    details={"co_id": co_id},
                )
            try:
                weight = mapping_weight(entry)
            except ValueError as exc:
                raise OutcomeError("invalid_weight", str(exc)) from exc
            if weight is None:
                raise OutcomeError(
                    "missing_weight",
                    "Each CO-PO/PSO entry needs an institution-supplied weight or strength.",
                )
            cleaned.append(entry)
        version = int(data.get("version") or self.store.next_program_version(institution_id, course_id))
        stored = ProgramMappingSet(
            course_id=course_id,
            institution_id=institution_id,
            version=version,
            source=str(data.get("source") or "institution"),
            approved=bool(data.get("approved", True)),
            entries=cleaned,
        )
        self.store.put_program_map(stored.model_dump())
        return stored

    def ingest_evidence(
        self,
        *,
        course_id: str,
        institution_id: str,
        records: list[dict[str, Any] | EvidenceRecord],
        student_ids: list[str] | None = None,
        actor_id: str,
        actor_role: str,
    ) -> dict[str, Any]:
        self._assert_faculty(
            course_id=course_id,
            institution_id=institution_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        accepted = []
        excluded = {"unreviewed": 0, "invalid": 0, "duplicate": 0, "cross_course": 0, "unapproved": 0}
        seen: set[str] = set()
        for item in records:
            row = item.model_dump() if isinstance(item, EvidenceRecord) else EvidenceRecord(**item).model_dump()
            if row["course_id"] != course_id or row["institution_id"] != institution_id:
                excluded["cross_course"] += 1
                continue
            if row["evidence_id"] in seen:
                excluded["duplicate"] += 1
                continue
            seen.add(row["evidence_id"])
            if row["status"] == "unreviewed" or not row.get("faculty_approved"):
                excluded["unreviewed"] += 1
                continue
            if row["status"] == "invalid":
                excluded["invalid"] += 1
                continue
            try:
                validate_max_score(row.get("max_score"))
                validate_score(row.get("artifact_score"), row.get("max_score"), field="artifact_score")
                validate_score(row.get("competency_score"), row.get("max_score"), field="competency_score")
            except ValueError as exc:
                message = str(exc)
                if "finite" in message:
                    raise OutcomeError("invalid_score", message) from exc
                if "maximum marks" in message and "greater than zero" in message:
                    raise OutcomeError("invalid_max_score", message) from exc
                raise OutcomeError("invalid_score", message) from exc
            accepted.append(row)
        self.store.put_evidence(institution_id, course_id, accepted)
        if student_ids is not None:
            self.store.put_cohort(institution_id, course_id, student_ids)
        elif not self.store.get_cohort(institution_id, course_id):
            inferred = sorted({row["student_id"] for row in accepted})
            self.store.put_cohort(institution_id, course_id, inferred)
        return {"accepted": len(accepted), "excluded": excluded, "labelled_fixture": True}

    def confirmed_maps(self, institution_id: str, course_id: str) -> dict[str, list[str]]:
        confirmed: dict[str, list[str]] = {}
        for row in self.store.list_question_maps(institution_id, course_id):
            if row.get("status") == "confirmed":
                confirmed[row["question_id"]] = list(row.get("confirmed_cos") or [])
        return confirmed

    def course_gaps(
        self,
        *,
        course_id: str,
        institution_id: str,
        actor_id: str = "faculty",
        actor_role: str = "faculty",
        principal: RagPrincipal | None = None,
        weak_threshold: float = 0.6,
        strong_threshold: float = 0.75,
    ) -> GapReport:
        self._assert_faculty(
            course_id=course_id,
            institution_id=institution_id,
            actor_id=actor_id,
            actor_role=actor_role,
            principal=principal,
        )
        outcomes = self.store.get_course_outcomes(institution_id, course_id)
        if not outcomes:
            raise OutcomeError("no_approved_outcomes", "Faculty-approved course outcomes are required.")
        questions = self.questions.get(f"{institution_id}::{course_id}") or []
        confirmed = self.confirmed_maps(institution_id, course_id)
        evidence = self.store.get_evidence(institution_id, course_id)
        students = self.store.get_cohort(institution_id, course_id)
        co_rows = [
            co_attainment(
                co_id=item["co_id"],
                student_ids=students,
                questions=questions,
                confirmed=confirmed,
                evidence=evidence,
                weak_threshold=weak_threshold,
                strong_threshold=strong_threshold,
            )
            for item in outcomes
        ]
        program = self.store.latest_program_map(institution_id, course_id)
        po_rows: list[dict[str, Any]] = []
        pso_rows: list[dict[str, Any]] = []
        if program:
            po_ids = sorted({entry["target_id"] for entry in program["entries"] if entry["target_kind"] == "PO"})
            pso_ids = sorted({entry["target_id"] for entry in program["entries"] if entry["target_kind"] == "PSO"})
            for target_id in po_ids:
                artifact = aggregate_program_outcome(
                    target_id=target_id,
                    kind="PO",
                    co_rows=co_rows,
                    entries=program["entries"],
                    field="artifact_attainment",
                    student_count=len(students),
                )
                competency = aggregate_program_outcome(
                    target_id=target_id,
                    kind="PO",
                    co_rows=co_rows,
                    entries=program["entries"],
                    field="competency_attainment",
                    student_count=len(students),
                )
                po_rows.append(_merge_program_rows(artifact, competency))
            for target_id in pso_ids:
                artifact = aggregate_program_outcome(
                    target_id=target_id,
                    kind="PSO",
                    co_rows=co_rows,
                    entries=program["entries"],
                    field="artifact_attainment",
                    student_count=len(students),
                )
                competency = aggregate_program_outcome(
                    target_id=target_id,
                    kind="PSO",
                    co_rows=co_rows,
                    entries=program["entries"],
                    field="competency_attainment",
                    student_count=len(students),
                )
                pso_rows.append(_merge_program_rows(artifact, competency))

        weak = [row["outcome_id"] for row in co_rows if row["band"] == "weak"]
        strong = [row["outcome_id"] for row in co_rows if row["band"] == "strong"]
        recommendations = []
        outcome_lookup = {item["co_id"]: item for item in outcomes}
        for co_id in weak:
            description = outcome_lookup[co_id]["description"]
            citations = retrieve_rewrite_context(
                course_id=course_id,
                institution_id=institution_id,
                query=f"{co_id} {description}",
                actor_id=actor_id,
            )
            recommendations.append(
                {
                    "co_id": co_id,
                    "audience": "faculty",
                    "note": "Cited course material for faculty remediation planning.",
                    "citations": [
                        {
                            "chunk_id": citation.chunk_id,
                            "source": citation.source,
                            "page": citation.page,
                            "text": citation.text,
                        }
                        for citation in citations
                    ],
                }
            )

        coverage = {
            row["outcome_id"]: row.get("coverage_detail")
            for row in co_rows
        }
        labelled = all(item.get("labelled_fixture", True) for item in evidence) if evidence else True
        report = GapReport(
            course_id=course_id,
            institution_id=institution_id,
            labelled_fixture=labelled,
            formulas=FORMULAS,
            assumptions=ASSUMPTIONS,
            thresholds={"weak": weak_threshold, "strong": strong_threshold},
            mapping_version=(program or {}).get("version"),
            student_count=len(students),
            co_attainment=[{k: v for k, v in row.items() if k != "coverage_detail"} for row in co_rows],
            po_attainment=po_rows,
            pso_attainment=pso_rows,
            weak_cos=weak,
            strong_cos=strong,
            coverage=coverage,
            recommendations=recommendations,
            excluded_evidence={},
        )
        return report


_SERVICE: GapService | None = None


def get_gap_service() -> GapService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = GapService()
    return _SERVICE


def reset_gap_service() -> None:
    global _SERVICE
    _SERVICE = None
