# P3 Phase 6 — unresolved dependencies

Class-gap analytics currently run on labelled synthetic fixtures.

## P1
| Dependency | Needed for |
|---|---|
| Faculty auth / course enrolment | Bind `GET /courses/{id}/gaps` to a real principal |
| Course, enrolment, and score tables | Durable cohort and assessment records |
| Router mount | `GET /courses/{id}/gaps` |
| Variant publish/allocate | Student assignment after P3 verification guards |

## P2 / P4
| Dependency | Status | P3 stand-in |
|---|---|---|
| Finalized artifact and competency evidence | Unavailable | Labelled synthetic fixtures |
| `llm.complete` | Stub | Deterministic RAG/overlap mapping suggestions |
| Student grading / viva | Out of P3 scope | Not implemented |

P3 does not invent course outcomes, institutional PO/PSO maps, or student competency results. Missing evidence stays unavailable.
