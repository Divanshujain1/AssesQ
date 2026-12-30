# Folder Ownership & Anti-Clash Rules

Every team member owns **strictly isolated folders, dependency files, tests, and branches** so all 5 people can push daily PRs without merge conflicts.

## Ownership matrix

| Member | Role | Owned source folders | Requirements | Tests | Plan doc | Branch prefix |
|---|---|---|---|---|---|---|
| **P1** | Platform & Backend Lead (merge owner) | `backend/app/{core,auth,db,workflow,export}/`, `infra/`, `.github/` | `backend/requirements/requirements-p1.txt` | `backend/tests/p1/` | [P1.md](team/P1.md) | `p1/<task>` |
| **P2** | Assessment AI (Solvers & Marking) | `backend/app/{llm,solver,marking}/`, `eval/` | `backend/requirements/requirements-p2.txt` | `backend/tests/p2/` | [P2.md](team/P2.md) | `p2/<task>` |
| **P3** | Documents, RAG & Rewrite | `backend/app/{ingest,rag,rewrite}/` | `backend/requirements/requirements-p3.txt` | `backend/tests/p3/` | [P3.md](team/P3.md) | `p3/<task>` |
| **P4** | Student Verification (Viva & Code) | `backend/app/{analysis,viva,sandbox}/` | `backend/requirements/requirements-p4.txt` | `backend/tests/p4/` | [P4.md](team/P4.md) | `p4/<task>` |
| **P5** | Frontend, QA & Demo | `frontend/`, `tests/e2e/` | `frontend/package.json` | `tests/e2e/` | [P5.md](team/P5.md) | `p5/<task>` |

## Shared files (high-clash risk — P1 merges only)

| File | Rule |
|---|---|
| `backend/app/main.py` | Only mounts each module's `router.py`. Keep edits to 1–2 lines per PR; coordinate with P1. |
| `backend/app/shared/contracts.py` | Single source of truth for enums, `QuestionRecord`, and error envelope. Change only via PR with P1 approval. |
| `backend/app/shared/interfaces.py` | Protocols for `llm.complete`, `rag.retrieve`, and `sandbox.run`. Change only via PR with P1 approval. |
| `backend/requirements.txt` | Aggregator only (`-r requirements/requirements-pX.txt`). Never add packages directly here. |
| `backend/tests/conftest.py` | Shared fixtures only; put your own tests in `backend/tests/pX/`. |
| `docs/CONTRACTS.md` | Change only via PR with P1 approval and announce in daily standup. |

## Naming & conflict-free rules

1. **One router per domain module:** Each backend package exports a FastAPI `APIRouter` named `router` in `<module>/router.py` (never edit another member's `router.py`).
2. **One owner per database file:** All schema migrations live in `backend/app/db/migrations/` and are numbered & merged by **P1** only (`001_...`, `002_...`). If P2/P3/P4 need a column, open an issue or PR comment for P1 rather than editing `models.py`.
3. **One requirements file per backend owner:** Add Python deps to `backend/requirements/requirements-p1.txt` … `p4.txt` only.
4. **One test folder per owner:** Write tests inside `backend/tests/p1/`, `p2/`, `p3/`, `p4/`, or `tests/e2e/` (P5).
5. **Cross-module calls go through contracts only:**
   - P3 & P4 call `app.llm.client.complete(model, prompt, schema)` (P2) — never import provider SDKs directly.
   - P2 & P4 call `app.rag.retriever.retrieve(course_id, query)` (P3) — never query Qdrant directly.
   - P3 calls `app.sandbox.runner.run(code, language, tests)` (P4) — never call Judge0 directly.
   - Nobody outside `app.db.vault` (P1) queries `grading_vault` directly.
6. **Zero-clash on `POST /submissions/{id}/score`:**
   - **P2** owns the artifact score & second-model consistency check inside `backend/app/marking/service.py` (route `/submissions/{id}/score`).
   - **P4** exposes `compute_competency_score(submission_id)` inside `backend/app/viva/competency_scorer.py`; P2's router combines both into the single contract response.
7. **Zero-clash on `POST /assignments/{id}/documents`:**
   - **P1** provides `app.core.storage.upload_file(...)` and `app.core.queue.enqueue(...)`.
   - **P3** owns the route in `backend/app/ingest/router.py` and calls P1's storage/queue helpers.
8. **Branch naming:** `<owner>/<short-kebab-task>`, e.g. `p1/auth-rbac`, `p2/blind-solver`, `p3/hybrid-rag`, `p4/judge0-runner`, `p5/faculty-rewrite-ui`.
9. **Daily plan log:** Update only your own `docs/team/P#.md` before stopping each day.

## Security boundaries enforced by folder layout

- **Grading vault isolation:** Answer keys and hidden tests live exclusively in `backend/app/db/vault.py` (server-only). `backend/app/solver/blind_solver.py` and `backend/app/rag/` MUST never import `vault.py`.
- **Untrusted student input:** Always route student code/text through `backend/app/marking/injection_guard.py` before LLM prompts, and execute student code only through `backend/app/sandbox/runner.py`.
- **Secrets:** Never commit `.env`, API keys, answer keys, or real student data.
