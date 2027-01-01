# P3 Phase 3 — unresolved P1 and P2 dependencies

Question segmentation currently runs on local fixtures and the Phase 2 parsed-document format.

## P1
| Dependency | Needed for |
|---|---|
| `questions` table + migrations | Persist original and corrected question records |
| Auth / faculty RBAC | Bind `actor_id` on PATCH/approve |
| `app.main` router mount | `GET/PATCH /assignments/{id}/questions` |
| Assignment IDs from course APIs | Stable `assignment_id` instead of local fallback to `doc_id` |

## P2
| Dependency | Needed for |
|---|---|
| `llm.complete(model, prompt, schema)` | Optional structured fallback on ambiguous papers |
| Solver service input contract | Consume approved `{question_text, marks, time_minutes, type}` payloads |
| Stress-test job | Run only after `records_for_solver()` succeeds |

P3 never sends answer keys or hidden tests to the LLM fallback, and unapproved records are blocked at `QuestionService.records_for_solver()`.
