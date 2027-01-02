"""Owner: P3 - Synthetic DSA evidence and an independent expected-results oracle.

The oracle reimplements the documented formulas. It does not call GapService.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from tests.p3.acceptance.catalog import program_maps, student_profiles

QUESTIONS = [
    {"question_id": "q_search", "text": "Explain the binary search invariant.", "marks": 8, "outcomes": ["CO2"]},
    {"question_id": "q_list", "text": "Reverse a linked list and state complexity.", "marks": 6, "outcomes": ["CO2", "CO3"]},
    {"question_id": "q_hash", "text": "Design a hash table.", "marks": 8, "outcomes": ["CO4"], "or_group": "dsa-or-3"},
    {"question_id": "q_bst", "text": "Design a BST insertion algorithm.", "marks": 8, "outcomes": ["CO4"], "or_group": "dsa-or-3"},
    {"question_id": "q_graph", "text": "Trace BFS on the campus network.", "marks": 8, "outcomes": ["CO5"]},
]

CONFIRMED = {
    "q_search": ["CO2"],
    "q_list": ["CO2", "CO3"],
    "q_hash": ["CO4"],
    "q_bst": ["CO4"],
    "q_graph": ["CO5"],
}


def _band_scores(band: str, student_index: int) -> tuple[float, float]:
    if band == "strong":
        return 7.0 + (student_index % 2) * 0.5, 7.5
    if band == "mixed":
        return 5.0, 4.5
    if band == "weak":
        return 2.0, 1.5
    return 4.0, 3.0


def evidence_records() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, student in enumerate(student_profiles(), start=1):
        student_id = student["student_id"]
        band = student["band"]
        artifact, competency = _band_scores(band, index)
        if band == "missing":
            continue
        chosen_or = "q_hash" if index % 2 else "q_bst"
        for question_id, max_score in (
            ("q_search", 8),
            ("q_list", 6),
            (chosen_or, 8),
        ):
            rows.append(
                {
                    "evidence_id": f"{student_id}:{question_id}",
                    "student_id": student_id,
                    "question_id": question_id,
                    "course_id": "dsa-101",
                    "institution_id": "northbridge",
                    "artifact_score": min(artifact, max_score) if question_id != "q_list" else min(artifact - 1, max_score),
                    "competency_score": None if band == "mixed" and question_id == "q_list" else min(competency, max_score),
                    "max_score": max_score,
                    "status": "final",
                    "faculty_approved": True,
                    "labelled_fixture": True,
                }
            )
        if band != "missing":
            rows.append(
                {
                    "evidence_id": f"{student_id}:q_graph:correctness",
                    "student_id": student_id,
                    "question_id": "q_graph",
                    "course_id": "dsa-101",
                    "institution_id": "northbridge",
                    "artifact_score": min(artifact, 8),
                    "competency_score": min(competency, 8),
                    "max_score": 8,
                    "rubric_criterion": "correctness",
                    "status": "final",
                    "faculty_approved": True,
                    "labelled_fixture": True,
                }
            )
            rows.append(
                {
                    "evidence_id": f"{student_id}:q_graph:explanation",
                    "student_id": student_id,
                    "question_id": "q_graph",
                    "course_id": "dsa-101",
                    "institution_id": "northbridge",
                    "artifact_score": min(max(artifact - 1, 0), 8),
                    "competency_score": min(max(competency - 1, 0), 8),
                    "max_score": 8,
                    "rubric_criterion": "explanation",
                    "status": "final",
                    "faculty_approved": True,
                    "labelled_fixture": True,
                }
            )
    rows.append(dict(rows[0]))  # duplicate evidence_id
    rows.append(
        {
            "evidence_id": "unreviewed-1",
            "student_id": "s01",
            "question_id": "q_search",
            "course_id": "dsa-101",
            "institution_id": "northbridge",
            "artifact_score": 1,
            "competency_score": 1,
            "max_score": 8,
            "status": "unreviewed",
            "faculty_approved": False,
            "labelled_fixture": True,
        }
    )
    rows.append(
        {
            "evidence_id": "cross-course-1",
            "student_id": "s01",
            "question_id": "q_search",
            "course_id": "dbms-202",
            "institution_id": "northbridge",
            "artifact_score": 8,
            "competency_score": 8,
            "max_score": 8,
            "status": "final",
            "faculty_approved": True,
            "labelled_fixture": True,
        }
    )
    return rows


def invalid_score_record() -> dict[str, Any]:
    return {
        "evidence_id": "invalid-score",
        "student_id": "s01",
        "question_id": "q_search",
        "course_id": "dsa-101",
        "institution_id": "northbridge",
        "artifact_score": 99,
        "competency_score": 1,
        "max_score": 8,
        "status": "final",
        "faculty_approved": True,
        "labelled_fixture": True,
    }


def _normalize(score: float | None, max_score: float | None) -> float | None:
    if score is None or max_score in (None, 0):
        return None
    return float(score) / float(max_score)


def _question_score(rows: list[dict[str, Any]], field: str) -> float | None:
    values = []
    seen: set[str] = set()
    for row in rows:
        criterion = str(row.get("rubric_criterion") or "")
        key = criterion or "__question__"
        if key in seen and criterion:
            continue
        if criterion:
            seen.add(criterion)
        normalized = _normalize(row.get(field), row.get("max_score"))
        if normalized is not None:
            values.append(normalized)
    if not values:
        return None
    return sum(values) / len(values)


def _student_co(student_id: str, co_id: str, evidence: list[dict[str, Any]], field: str) -> float | None:
    by_question: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in evidence:
        if row["student_id"] != student_id:
            continue
        if co_id not in CONFIRMED.get(row["question_id"], []):
            continue
        by_question[row["question_id"]].append(row)
    lookup = {item["question_id"]: item for item in QUESTIONS}
    used: set[str] = set()
    scores: list[float] = []
    for question_id, rows in by_question.items():
        group = lookup.get(question_id, {}).get("or_group")
        if group:
            if group in used:
                continue
            sibling_scores = []
            for sibling in QUESTIONS:
                if sibling.get("or_group") == group and co_id in CONFIRMED.get(sibling["question_id"], []):
                    value = _question_score(by_question.get(sibling["question_id"]) or [], field)
                    if value is not None:
                        sibling_scores.append(value)
            if sibling_scores:
                scores.append(max(sibling_scores))
                used.add(group)
            continue
        value = _question_score(rows, field)
        if value is not None:
            scores.append(value)
    if not scores:
        return None
    return sum(scores) / len(scores)


def accepted_evidence(records: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    accepted = []
    seen: set[str] = set()
    for row in records or evidence_records():
        if row["course_id"] != "dsa-101" or row["institution_id"] != "northbridge":
            continue
        if row["evidence_id"] in seen:
            continue
        seen.add(row["evidence_id"])
        if row["status"] == "unreviewed" or not row.get("faculty_approved"):
            continue
        accepted.append(row)
    return accepted


def expected_report() -> dict[str, Any]:
    students = [item["student_id"] for item in student_profiles()]
    evidence = accepted_evidence()
    co_rows = []
    for co_id in ["CO1", "CO2", "CO3", "CO4", "CO5"]:
        artifact_scores = []
        competency_scores = []
        missing_artifact = 0
        missing_competency = 0
        for student_id in students:
            artifact = _student_co(student_id, co_id, evidence, "artifact_score")
            competency = _student_co(student_id, co_id, evidence, "competency_score")
            if artifact is None:
                missing_artifact += 1
            else:
                artifact_scores.append(artifact)
            if competency is None:
                missing_competency += 1
            else:
                competency_scores.append(competency)
        artifact_attainment = sum(artifact_scores) / len(artifact_scores) if artifact_scores else None
        competency_attainment = sum(competency_scores) / len(competency_scores) if competency_scores else None
        band_source = competency_attainment if competency_attainment is not None else artifact_attainment
        if band_source is None:
            band = "unavailable"
        elif band_source < 0.6:
            band = "weak"
        elif band_source >= 0.75:
            band = "strong"
        else:
            band = "meets"
        co_rows.append(
            {
                "outcome_id": co_id,
                "artifact_attainment": artifact_attainment,
                "competency_attainment": competency_attainment,
                "artifact_denominator": len(artifact_scores),
                "competency_denominator": len(competency_scores),
                "missing_artifact_count": missing_artifact,
                "missing_competency_count": missing_competency,
                "band": band,
            }
        )

    def _weight(entry: dict[str, Any]) -> float:
        return float(entry["weight"] if entry.get("weight") is not None else entry["strength"])

    def _aggregate(target_id: str, kind: str, field: str) -> dict[str, Any]:
        mapped = []
        available = []
        missing = []
        mapped_weight = 0.0
        available_weight = 0.0
        weighted = []
        for entry in program_maps()["dsa-101"]:
            if entry["target_id"] != target_id or entry["target_kind"] != kind:
                continue
            weight = _weight(entry)
            mapped.append(entry["co_id"])
            mapped_weight += weight
            row = next(item for item in co_rows if item["outcome_id"] == entry["co_id"])
            value = row[field]
            if value is None:
                missing.append(entry["co_id"])
                continue
            available.append(entry["co_id"])
            available_weight += weight
            weighted.append(weight * float(value))
        attainment = (sum(weighted) / available_weight) if available_weight else None
        if not mapped or not available:
            status = "unavailable"
        elif missing:
            status = "partial"
        else:
            status = "complete"
        return {
            "outcome_id": target_id,
            "attainment": attainment,
            "available_cos": available,
            "missing_cos": missing,
            "coverage_status": status,
            "mapped_weight_coverage": (available_weight / mapped_weight) if mapped_weight else None,
        }

    return {
        "labelled_synthetic": True,
        "indicative": True,
        "student_count": 30,
        "co_attainment": co_rows,
        "po": {
            "PO1_artifact": _aggregate("PO1", "PO", "artifact_attainment"),
            "PO1_competency": _aggregate("PO1", "PO", "competency_attainment"),
            "PO2_artifact": _aggregate("PO2", "PO", "artifact_attainment"),
            "PO2_competency": _aggregate("PO2", "PO", "competency_attainment"),
        },
        "pso": {
            "PSO1_artifact": _aggregate("PSO1", "PSO", "artifact_attainment"),
            "PSO1_competency": _aggregate("PSO1", "PSO", "competency_attainment"),
        },
        "notes": [
            "CO1 has no mapped assessment evidence and must remain unavailable.",
            "Missing competency on mixed-band linked-list rows is excluded, not zeroed.",
            "Artifact marks and demonstrated competency are reported separately.",
        ],
    }
