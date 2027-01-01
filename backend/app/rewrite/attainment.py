"""Owner: P3 - Documented indicative attainment formulas. Not an NBA/NAAC method."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

FORMULAS = {
    "normalize": "normalized = score / max_score when max_score > 0; scores already in 0..1 stay unchanged if max_score is 1.",
    "student_co_score": (
        "For one student and one CO, average the student's unique finalized question scores "
        "mapped to that CO. Rubric criteria for the same question are averaged first. "
        "OR-group siblings contribute at most one score: the attempted sibling."
    ),
    "co_attainment": (
        "CO attainment = mean(student CO scores) over students with available evidence. "
        "Missing evidence is excluded from the mean and counted separately. "
        "If the denominator is 0, attainment is unavailable rather than zero."
    ),
    "coverage": (
        "CO coverage = assessable units mapped to the CO / total assessable units. "
        "An optional OR group counts as one unit."
    ),
    "po_pso": (
        "PO_j or PSO_j = sum(weight_ij * CO_i attainment) / sum(weight_ij) over COs with "
        "available attainment and an institution-supplied mapping. "
        "If weight is omitted, the supplied strength is used as the weight. "
        "Mapped COs without attainment are excluded from that mean and reported as missing. "
        "mapped_weight_coverage = available mapped weight / total mapped weight."
    ),
}

ASSUMPTIONS = [
    "Artifact marks and demonstrated competency are aggregated separately.",
    "Only faculty-approved, finalized evidence is used.",
    "Unreviewed or invalid records are excluded.",
    "Missing evidence is unavailable, not zero.",
    "Suggested question-to-CO maps are unused until faculty confirmation.",
    "Institutional CO-PO and CO-PSO weights are consumed as supplied and never invented.",
    "Outputs are indicative academic analytics and require institutional validation.",
    "Partial PO/PSO coverage is reported explicitly and is not treated as complete attainment.",
]


def _as_finite_number(value: Any, *, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number")
    return number


def validate_max_score(max_score: float | None) -> float:
    ceiling = 1.0 if max_score is None else _as_finite_number(max_score, field="max_score")
    if ceiling <= 0:
        raise ValueError("maximum marks must be greater than zero")
    return ceiling


def validate_score(score: float | None, max_score: float | None, *, field: str) -> float | None:
    if score is None:
        return None
    value = _as_finite_number(score, field=field)
    ceiling = validate_max_score(max_score)
    if value < 0 or value > ceiling:
        raise ValueError(f"{field} must be between 0 and the maximum marks")
    return value


def validate_mapping_weight(entry: dict[str, Any]) -> float:
    raw = entry.get("weight")
    if raw is None:
        raw = entry.get("strength")
    if raw is None:
        raise ValueError("Each CO-PO/PSO entry needs an institution-supplied weight or strength.")
    weight = _as_finite_number(raw, field="weight")
    if weight <= 0:
        raise ValueError("Mapping weight must be greater than zero")
    return weight


def normalize_score(score: float | None, max_score: float | None) -> float | None:
    if score is None:
        return None
    try:
        value = validate_score(score, max_score, field="score")
        ceiling = validate_max_score(max_score)
    except ValueError:
        return None
    if value is None:
        return None
    return value / ceiling


def mapping_weight(entry: dict[str, Any]) -> float | None:
    try:
        return validate_mapping_weight(entry)
    except ValueError:
        if entry.get("weight") is None and entry.get("strength") is None:
            return None
        raise


def assessable_units(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    seen_groups: set[str] = set()
    for question in questions:
        group = question.get("or_group")
        if group:
            if group in seen_groups:
                continue
            siblings = [item for item in questions if item.get("or_group") == group]
            seen_groups.add(group)
            units.append(
                {
                    "unit_id": f"or:{group}",
                    "question_ids": [item["question_id"] for item in siblings],
                    "or_group": group,
                }
            )
            continue
        units.append(
            {
                "unit_id": question["question_id"],
                "question_ids": [question["question_id"]],
                "or_group": None,
            }
        )
    return units


def coverage_for_co(co_id: str, questions: list[dict[str, Any]], confirmed: dict[str, list[str]]) -> dict[str, Any]:
    units = assessable_units(questions)
    mapped = 0
    mapped_questions = 0
    for unit in units:
        unit_cos: set[str] = set()
        for question_id in unit["question_ids"]:
            unit_cos.update(confirmed.get(question_id) or [])
            if co_id in (confirmed.get(question_id) or []):
                mapped_questions += 1
        if co_id in unit_cos:
            mapped += 1
    total = len(units)
    return {
        "mapped_units": mapped,
        "total_units": total,
        "mapped_question_count": mapped_questions,
        "coverage": (mapped / total) if total else None,
    }


def _question_score(rows: list[dict[str, Any]], field: str) -> float | None:
    values = []
    seen_criteria: set[str] = set()
    for row in rows:
        criterion = str(row.get("rubric_criterion") or "")
        key = criterion or "__question__"
        if key in seen_criteria and criterion:
            continue
        if criterion:
            seen_criteria.add(criterion)
        normalized = normalize_score(row.get(field), row.get("max_score"))
        if normalized is not None:
            values.append(normalized)
    if not values:
        return None
    return sum(values) / len(values)


def student_co_scores(
    *,
    student_id: str,
    co_id: str,
    questions: list[dict[str, Any]],
    confirmed: dict[str, list[str]],
    evidence: list[dict[str, Any]],
    field: str,
) -> float | None:
    by_question: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in evidence:
        if row.get("student_id") != student_id:
            continue
        question_id = str(row.get("question_id") or "")
        if co_id not in (confirmed.get(question_id) or []):
            continue
        by_question[question_id].append(row)

    question_lookup = {item["question_id"]: item for item in questions}
    used_groups: set[str] = set()
    scores: list[float] = []
    for question_id, rows in by_question.items():
        question = question_lookup.get(question_id) or {}
        group = question.get("or_group")
        if group:
            if group in used_groups:
                continue
            sibling_ids = [
                item["question_id"]
                for item in questions
                if item.get("or_group") == group and co_id in (confirmed.get(item["question_id"]) or [])
            ]
            sibling_scores = []
            for sibling_id in sibling_ids:
                sibling_score = _question_score(by_question.get(sibling_id) or [], field)
                if sibling_score is not None:
                    sibling_scores.append(sibling_score)
            if sibling_scores:
                scores.append(max(sibling_scores))
                used_groups.add(group)
            continue
        score = _question_score(rows, field)
        if score is not None:
            scores.append(score)
    if not scores:
        return None
    return sum(scores) / len(scores)


def co_attainment(
    *,
    co_id: str,
    student_ids: list[str],
    questions: list[dict[str, Any]],
    confirmed: dict[str, list[str]],
    evidence: list[dict[str, Any]],
    weak_threshold: float,
    strong_threshold: float,
) -> dict[str, Any]:
    artifact_scores = []
    competency_scores = []
    missing_artifact = 0
    missing_competency = 0
    for student_id in student_ids:
        artifact = student_co_scores(
            student_id=student_id,
            co_id=co_id,
            questions=questions,
            confirmed=confirmed,
            evidence=evidence,
            field="artifact_score",
        )
        competency = student_co_scores(
            student_id=student_id,
            co_id=co_id,
            questions=questions,
            confirmed=confirmed,
            evidence=evidence,
            field="competency_score",
        )
        if artifact is None:
            missing_artifact += 1
        else:
            artifact_scores.append(artifact)
        if competency is None:
            missing_competency += 1
        else:
            competency_scores.append(competency)

    coverage = coverage_for_co(co_id, questions, confirmed)
    competency_attainment = (
        sum(competency_scores) / len(competency_scores) if competency_scores else None
    )
    artifact_attainment = sum(artifact_scores) / len(artifact_scores) if artifact_scores else None
    band_source = competency_attainment if competency_attainment is not None else artifact_attainment
    if band_source is None:
        band = "unavailable"
    elif band_source < weak_threshold:
        band = "weak"
    elif band_source >= strong_threshold:
        band = "strong"
    else:
        band = "meets"
    return {
        "outcome_id": co_id,
        "kind": "CO",
        "artifact_attainment": artifact_attainment,
        "competency_attainment": competency_attainment,
        "student_count": len(student_ids),
        "artifact_denominator": len(artifact_scores),
        "competency_denominator": len(competency_scores),
        "missing_artifact_count": missing_artifact,
        "missing_competency_count": missing_competency,
        "band": band,
        "coverage": coverage["coverage"],
        "mapped_question_count": coverage["mapped_question_count"],
        "coverage_detail": coverage,
    }


def aggregate_program_outcome(
    *,
    target_id: str,
    kind: str,
    co_rows: list[dict[str, Any]],
    entries: list[dict[str, Any]],
    field: str,
    student_count: int,
) -> dict[str, Any]:
    weights = []
    weighted = []
    mapped_cos: list[str] = []
    available_cos: list[str] = []
    missing_cos: list[str] = []
    mapped_weight = 0.0
    available_weight = 0.0
    for entry in entries:
        if entry.get("target_id") != target_id or entry.get("target_kind") != kind:
            continue
        weight = mapping_weight(entry)
        if weight is None:
            continue
        co_id = str(entry.get("co_id") or "")
        mapped_cos.append(co_id)
        mapped_weight += weight
        co_row = next((row for row in co_rows if row["outcome_id"] == co_id), None)
        value = None if co_row is None else co_row.get(field)
        if value is None:
            missing_cos.append(co_id)
            continue
        available_cos.append(co_id)
        available_weight += weight
        weights.append(weight)
        weighted.append(weight * float(value))
    attainment = (sum(weighted) / available_weight) if weights and available_weight else None
    if not mapped_cos or not available_cos:
        coverage_status = "unavailable"
    elif missing_cos:
        coverage_status = "partial"
    else:
        coverage_status = "complete"
    coverage = (available_weight / mapped_weight) if mapped_weight else None
    return {
        "outcome_id": target_id,
        "kind": kind,
        "artifact_attainment": attainment if field == "artifact_attainment" else None,
        "competency_attainment": attainment if field == "competency_attainment" else None,
        "student_count": student_count,
        "artifact_denominator": len(weights) if field == "artifact_attainment" else 0,
        "competency_denominator": len(weights) if field == "competency_attainment" else 0,
        "missing_artifact_count": len(missing_cos) if field == "artifact_attainment" else 0,
        "missing_competency_count": len(missing_cos) if field == "competency_attainment" else 0,
        "band": "unavailable" if attainment is None else "meets",
        "coverage": coverage,
        "mapped_question_count": 0,
        "contributing_weights": weights,
        "available_cos": available_cos,
        "missing_cos": missing_cos,
        "mapped_weight": mapped_weight or None,
        "available_weight": available_weight or None,
        "mapped_weight_coverage": coverage,
        "coverage_status": coverage_status,
    }
