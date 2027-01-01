# P3 Phase 4 — unresolved P1/P2 dependencies

Rewrite proposals currently run on local RAG fixtures and labelled mocks.

## P2
| Dependency | Status | P3 stand-in |
|---|---|---|
| `llm.complete(model, prompt, schema)` | Stub (`backend/app/llm/client.py` has no callable) | Labelled mock rewriter, `model=mock-rewrite` |
| Solver runs / `GET /assignments/{id}/report` | Stub | Caller-supplied report, or labelled mock with `resilience_score=null` |
| Post-rewrite re-test | Not started; P2 owns this | Out of Phase 4 scope |

P3 does not implement a solver or grader and does not fabricate resilience scores.

## P1
| Dependency | Needed for |
|---|---|
| `rewrites` table | Persist proposals beyond `backend/data/rewrite/proposals.json` |
| Auth / faculty RBAC | Bind reviewer identity |
| `app.main` router mount | `POST /questions/{id}/rewrite` |
| Assignment state `rewritten` | Record rewrite completion without publishing |
