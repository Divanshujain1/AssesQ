# P3 Phase 5 — unresolved P1/P2/P4 dependencies

Variant generation currently uses local stores, labelled LLM mocks, and a labelled sandbox mock.

## P4
| Dependency | Status | P3 stand-in |
|---|---|---|
| `sandbox.run(code, language, tests)` | Stub in `backend/app/sandbox/runner.py` | Labelled mock records the call; verification stays `pending` |
| Judge0 / isolated execution | P4-owned | Not implemented by P3; host execution is forbidden |

Expected outputs are never taken from an LLM. When P4 is missing they remain unset.

## P2
| Dependency | Status | P3 stand-in |
|---|---|---|
| `llm.complete` | Stub | Deterministic generation for parameterized coding questions; labelled mock text for written/design |
| Retest / resilience | P2-owned | `records_for_retest()` prepares payloads only; no scores are fabricated |

## P1
| Dependency | Needed for |
|---|---|
| `variants` / `variant_assignments` tables | Durable storage |
| Publish and allocate APIs | Student assignment of approved variants |
| Auth | Faculty reviewer identity |
| Router mount | `POST /questions/{id}/variants` |

Answer keys, hidden tests, expected outputs, and reference solutions stay out of student-facing variant records and the shared RAG index.
