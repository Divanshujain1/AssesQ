# Shared contracts (agree on Day 1; change only by PR with P1's approval)

## States
- **Assignment:** draft → indexed → stress_tested → rewritten → approved → published (`rewritten` may be skipped if faculty keeps the original)
- **Submission:** submitted → analysed → viva → challenge → scored → review → final

## Tables (starting point)
`users, courses, enrolments, assignments, questions, rubrics, documents, solver_runs, rewrites, variants, variant_assignments, submissions, analyses, viva_sessions, viva_turns, code_runs, scores, reviews, jobs, audit_log` and a server-only `grading_vault`.

## API (prefix `/api/v1`)
| Method and path | Owner | Returns |
|---|---|---|
| POST /courses, /assignments | P1 | object |
| POST /assignments/{id}/documents | P1 + P3 | job_id |
| GET, PATCH /assignments/{id}/questions | P3 | questions |
| POST /assignments/{id}/stress-test | P2 | job_id |
| GET /assignments/{id}/report | P2 | solver runs, score |
| POST /questions/{id}/rewrite | P3 | job_id |
| POST /questions/{id}/variants | P3 | job_id |
| POST /assignments/{id}/approve, /publish | P1 | state |
| POST /assignments/{id}/submissions | P1 | submission |
| POST /submissions/{id}/analyse | P4 | job_id |
| POST /submissions/{id}/viva, /viva/{sid}/answer | P4 | next question |
| POST /submissions/{id}/run | P4 | test results |
| POST /submissions/{id}/score | P2 + P4 | artifact and competency scores |
| POST /submissions/{id}/review | P1 | final state |
| GET /submissions/{id}/report | P4 | report, roadmap |
| GET /courses/{id}/gaps | P3 | outcome summary |
| GET /assignments/{id}/export.pdf | P1 | file |
| GET /jobs/{id} | P1 | queued / running / done / failed |

## Internal functions (mock these until ready)
- `rag.retrieve(course_id, query) -> [{chunk_id, text, source, page}]` (P3)
- `llm.complete(model, prompt, schema) -> validated JSON` (P2, used by P3 and P4)
- `sandbox.run(code, language, tests) -> results` (P4, used by P3 for variants)

## Question record
```json
{"id":"q1","text":"...","marks":10,"time_minutes":20,"outcomes":["CO2"],"type":"code|written|design","rubric":[{"criterion":"...","marks":4}]}
```
Errors use `{"error":{"code":"...","message":"..."}}`.
