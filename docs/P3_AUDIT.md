# P3 implementation audit and Phase 7 remediation

> Implementation branch: `feature/p3-document-rag-rewrite`  
> Implementation commit: `32f7f4fc81b0884fb7a16810e752ab1f6e6ba503`  
> P3 standalone acceptance and D9 semantic retrieval remediation are locally complete.  
> 123 regression tests passed.  
> The implementation is not yet merged into `main`.  
> Experimental relevance threshold: BGE cosine `0.561`. Evidence sufficiency remains unverified.  
> Multi-team integration and real LLM/sandbox verification remain pending.

Audit date: 1 January 2027  
Phase 7 remediation date: 1 January 2027  
Phase 8B acceptance remediation date: 1 January 2027  
Final acceptance verification date: 1 January 2027  
D9 investigation and remediation date: 1 January 2027  
Scope: P3-owned `backend/app/{ingest,rag,rewrite}` and `backend/tests/p3/`  
Sources: `P3.md`, `docs/team/P3.md`, `MASTER_PLAN.md`, `docs/CONTRACTS.md`, `tldr_TechFiesta’27 EE-03.pdf`  
Constraint: no new product features, no P1/P2/P4/P5 edits, no fabricated integration.

Classification key:

| Label | Meaning |
|---|---|
| `VERIFIED_REAL` | Exercised against the real local engine named by the requirement |
| `VERIFIED_LOCAL` | Exercised through P3 service APIs and local stores |
| `VERIFIED_MOCK` | Exercised with an explicitly labelled mock or synthetic fixture |
| `BLOCKED_BY_DEPENDENCY` | Implemented up to the P3 boundary; blocked by another owner |
| `INCOMPLETE` | Required or planned P3 work that is missing or defective |

## 1. Requirement coverage matrix

| Deliverable | Source | Status | Evidence |
|---|---|---|---|
| PDF/DOCX parsing | P3 Day 2, PPT parse/OCR | `VERIFIED_REAL` | Docling 2.159.2; ingest tests and both local E2E runs |
| OCR for scans | P3 Day 2, Master Plan Should | `VERIFIED_REAL` | RapidOCR full-page path; scanned ingest/question tests |
| Question records, marks, CO, rubric | P3 Day 3, CONTRACTS | `VERIFIED_LOCAL` | Deterministic splitter; 8 E2E records from the university paper |
| Faculty correction and approval | P3 Day 3 | `VERIFIED_LOCAL` | PATCH service + `approve_questions`; solver payload after approval. Declared/computed mismatch now requires `acknowledge_total_mismatch` |
| Chunking with course metadata | P3 Day 4 | `VERIFIED_LOCAL` | Isolation tests keep `course_id`, `institution_id`, source, page |
| BGE-small + BM25 into Qdrant | P3 Day 4, PPT | `VERIFIED_REAL` | Phase-1 tests and Phase 7 BGE/Qdrant E2E |
| BM25 library `rank-bm25` | requirements-p3.txt | `VERIFIED_LOCAL` | Package is not installed; in-tree BM25 fallback is used |
| RRF + FlashRank, top 4–6, citations | P3 Day 5, PPT | `VERIFIED_REAL` | Phase-1 eval and BGE E2E rerank path returned `rerank_score` |
| Institution and course filters | P3 Day 5 | `VERIFIED_LOCAL` | Scoped retrieve works; institution-less retrieve fails closed when ownership is ambiguous |
| `retrieve(course_id, query)` contract | CONTRACTS | `VERIFIED_LOCAL` | Two-argument call remains valid when one institution owns the course |
| Rewrite grounded in RAG | P3 Day 6, PPT redesign | `VERIFIED_MOCK` | Citations present; `llm_execution=mock` |
| Rewrite keeps marks, outcomes, time | P3 Day 6 | `VERIFIED_LOCAL` | Rewrite tests |
| Faculty rewrite approval; publish blocked | PPT human control | `VERIFIED_LOCAL` | Rewrite tests |
| Approved rewrite/variant staleness | Phase 7 audit defect | `VERIFIED_LOCAL` | Source revision change marks approved proposals and dependent variants stale |
| P2 retest / resilience comparison | PPT step 04, Master Plan | `BLOCKED_BY_DEPENDENCY` | Mock report keeps `resilience_score=null` |
| Equivalent variants, distinct inputs | P3 Day 7, PPT publish | `VERIFIED_LOCAL` | Deterministic seeded coding inputs |
| Expected outputs from running code | P3 done-when, PPT | `BLOCKED_BY_DEPENDENCY` | P4 `sandbox.run` is absent; verification stays `pending` |
| Variant faculty review; P1 publish/allocate blocked | Phase 5/6 guards | `VERIFIED_LOCAL` | Pending/failed/stale student-record guards |
| CO mapping with faculty confirmation | P3 Day 8 | `VERIFIED_LOCAL` | Suggested maps unused until confirmation |
| CO–PO–PSO indicative analytics | P3 Day 8, PPT institutions | `VERIFIED_MOCK` | Labelled synthetic evidence only |
| Partial PO/PSO coverage | Phase 7 audit defect | `VERIFIED_LOCAL` | Reports available/missing COs, mapped weight coverage, complete/partial/unavailable |
| Analytics input validation | Phase 7 audit defect | `VERIFIED_LOCAL` | Invalid scores, max marks, and weights are rejected |
| `GET /courses/{id}/gaps` | CONTRACTS | `VERIFIED_LOCAL` | `GapService.course_gaps`; HTTP router unmounted |
| Answer keys never indexed | P3 done-when | `VERIFIED_REAL` | Ingest, RAG, and both E2E key uploads |
| Retrieval never returns another course | P3 done-when | `VERIFIED_LOCAL` | Isolation, phase-1, and BGE E2E tests |
| P3 error envelope | CONTRACTS | `VERIFIED_LOCAL` | Error classes and routers emit `{"error":{"code","message"}}` |
| Evaluation on rewrite/retrieval quality | P3 Day 9 | `INCOMPLETE` | Original, holdout, corrected, paraphrase, and independent-holdout retrieval metrics exist. Rerank paraphrase Recall@5 is 0.850. Independent holdout unsupported detection is 0.857. The 30–50 question rewrite study is not done |
| Demo course ingest and format limits | P3 Day 10 | `INCOMPLETE` | Limits exist in ingest config; demo-course pack is not produced |
| HTTP API mount and `/api/v1` | CONTRACTS, folder ownership | `BLOCKED_BY_DEPENDENCY` | FastAPI missing; `app.main` is a stub; routers resolve to `None` |

## 2. Actual test results

Command:

```bash
cd backend && PYTHONPATH=. .venv/bin/pytest tests/p3 -v --tb=short
```

Result after Phase 7: **106 passed**, 29 warnings, 36.82s.

| Suite | Tests | Result |
|---|---|---|
| Phase 7 audit-defect regressions | 30 | passed |
| RAG isolation | 12 | passed |
| RAG phase-1 integration (BGE + Qdrant) | 5 | passed |
| Ingestion and OCR | 19 | passed |
| Question segmentation | 15 | passed |
| Rewrite | 9 | passed |
| Variants | 9 | passed |
| Outcomes / Phase 5 guards | 7 | passed |
| **Total** | **106** | **passed** |

Warnings are Docling/Pydantic deprecations, not test failures.

The previous audit baseline was 76 passing tests. Phase 7 added 30 regression tests covering the five audit defects.

## 3. End-to-end P3-only test

### Hash / memory chained flow

Local temp data, hash embeddings, in-memory RAG:

1. Academic notes PDF upload → Docling parse → classified `academic_notes` → indexed. Status `indexed`.
2. `retrieve("dsa-101", "binary search invariant", institution_id="pict")` returned page-cited notes chunks.
3. Two-argument `retrieve("dsa-101", "binary search invariant")` succeeded because only `pict` owned the course, and returned contract fields.
4. Answer-key PDF upload → `stored_unindexed`. Query `ANSWER KEY TOKEN` did not leak.
5. Question-paper PDF upload → `stored_unindexed`, 8 structured questions, paper text absent from RAG.
6. Faculty correction of Q1 `time_minutes/type`, then `approve_questions`. Solver payload released only after approval.
7. Rewrite proposal for Q1: `needs_review`, mock LLM, citations `dsa-notes.pdf` pages 1–2, mock P2 report with `R=null`.
8. Faculty approved the rewrite. Two written variants generated from the approved rewrite and approved. Student records omitted keys and hidden tests.
9. Coding variant for the linked-list item: sandbox mock, verification `pending`, approval blocked with `verification_incomplete`.
10. Outcome mapping and class-gap analytics on labelled synthetic evidence for students `s1` and `s2`.

Sample labelled analytics from the hash E2E: CO2/CO3 competency `0.55` with denominator 1 and missing 1; CO4 unavailable; PO1 competency `0.55` with `coverage_status=complete` because the first three extracted questions covered CO2 and CO3.

Phase 7 security/analytics probes on that same flow:

- Unauthorized principal blocked.
- After indexing `other-college` notes for `dsa-101`, two-argument retrieve raised `Institution ownership for course 'dsa-101' is ambiguous`.
- Retrieve with `institution_id="pict"` did not return `OTHER_INSTITUTION_TOKEN`.
- Approved rewrite became `stale` after a source revision change; `approved_by=faculty-1` and rewritten text were preserved.
- Dependent approved variants became `stale` and could not be released (`stale_proposal`).
- Invalid scores, zero max marks, NaN, and negative weights were rejected.

### BGE + Qdrant + BM25 + RRF + FlashRank flow

A second local chain used Docling ingest, BGE `BAAI/bge-small-en-v1.5` 384-d vectors, Qdrant collection `assessiq_phase7_e2e`, in-tree BM25, RRF, and FlashRank:

- Notes indexed; retrieve returned contract chunks with page citations.
- Two-argument retrieve succeeded while ownership was unique.
- Dense, BM25, hybrid, and rerank modes returned only `pict` / `dsa-notes.pdf` hits. Rerank included `rerank_score`.
- Other-course token did not leak into `dsa-101`.
- Answer key and question paper stayed unindexed; 8 questions extracted.
- Rewrite citations were `dsa-notes.pdf` pages 1–2. Rewrite wording remained labelled mock because P2 `llm.complete` is still `None`.
- Written variants approved; student records omitted grading material.
- Analytics on labelled fixture evidence: PO1 competency `0.55`, `coverage_status=partial`, available `CO2`, missing `CO3`, mapped weight coverage `2/3`.
- Institution-less retrieve failed closed after a second campus was indexed.
- Approved rewrite and dependent variants became stale after the source revision changed.

This BGE chain still used labelled mock rewrite/variant wording, labelled mock sandbox verification, and labelled synthetic competency evidence.

### Mocked or blocked steps

| Step | What actually ran |
|---|---|
| Object storage and job queue | Local filesystem adapters, not P1 storage/queue |
| Hash / memory RAG | Used in the first chained E2E |
| BGE + Qdrant + FlashRank | Used in the second chained E2E and phase-1 tests |
| Question LLM fallback | Skipped; P2 client unavailable |
| Rewrite generation | Labelled `mock-rewrite` |
| P2 vulnerability / retest | Labelled mock, `resilience_score=null` |
| Variant wording | Labelled `mock-variant` for written items |
| Expected outputs | Labelled sandbox mock; verification pending |
| Competency evidence | Labelled synthetic fixtures |
| HTTP, auth, DB | Not invoked |

The E2E runs completed. They are P3-only local demonstrations, not multi-team integration.

## 4. Security findings

| Check | Result | Notes |
|---|---|---|
| Cross-course isolation | Pass | Other-course retrieve does not return DSA chunks |
| Cross-institution isolation with `institution_id` | Pass | Other-campus token blocked when institution is supplied |
| Cross-institution isolation without `institution_id` | Pass after Phase 7 | Unique ownership resolves; ambiguous ownership fails closed |
| Two-argument retrieve compatibility | Pass | Still returns `{chunk_id, text, source, page}` when one institution owns the course |
| Unauthorized principal | Pass | `retrieve_authorized` / `assert_course_access` block a guessed course |
| Answer-key and hidden-test exclusion | Pass | Indexing rejected; ingest stores keys unindexed |
| Prompt injection | Pass on rewrite tests | Mock path strips injection; injected LLM output is rejected |
| Citation validation | Pass | Fabricated chunk IDs rejected for rewrite and variants |
| Stale/unapproved variants | Pass | Stale variants cannot be assigned |
| Stale approved rewrite | Pass after Phase 7 | Approved proposals become stale; historical text and `approved_by` remain |
| Dependent variants after rewrite staleness | Pass after Phase 7 | Variants from a stale rewrite cannot be generated, approved, or released |
| Unapproved questions | Pass | Solver payload blocked until faculty approval |
| Pending sandbox verification | Pass | Coding variants cannot become student records |
| API error envelope | Pass on P3 routers | Routers now raise `detail={"error":{...}}`. FastAPI still wraps `detail` until P1 mounts a handler |
| Sensitive data in responses | Partial | Student variant records omit keys, hidden tests, expected outputs, reference solutions |
| Sensitive data at rest | Local only | `backend/data/**` JSON stores; gitignored except not a vault |
| Logs | Low exposure | P3 modules do not log document bodies; semantic chunker has a module logger |
| Gaps HTTP auth | Incomplete | Prepared route trusts query `actor_role=faculty` and constructs a principal for the requested course |

Production callers should pass `institution_id` or use `retrieve_authorized()`. Two-argument retrieve is a compatibility path for unambiguous ownership only.

## 5. Analytics validation

| Check | Result |
|---|---|
| Missing evidence treated as unavailable | Pass. Empty denominator yields `null`, not `0`. `None` scores stay missing |
| Duplicate evidence IDs | Pass. Later duplicate dropped |
| OR-group double counting | Pass. One unit and one student score |
| Unreviewed / invalid exclusion | Pass |
| Invalid scores rejected | Pass after Phase 7. Negative, above-max, and non-finite scores raise `invalid_score` |
| Zero or negative maximum marks rejected | Pass after Phase 7. Raises `invalid_max_score` |
| Invalid weights rejected | Pass after Phase 7. Missing weight still rejected. Zero, negative, and non-finite weights raise `invalid_weight` |
| Partial PO/PSO coverage reported | Pass after Phase 7. Available/missing COs, mapped weight coverage, and complete/partial/unavailable status are emitted |

`normalize_score` no longer rescales out-of-range values or treats `max_score=0` as `1.0`. Invalid leftover values normalize to `None` rather than zero.

Formulas documented in `attainment.py`:

- Student CO score: mean of unique finalized question scores; rubric criteria averaged first; OR group uses the attempted sibling.
- CO attainment: mean over students with available evidence.
- Coverage: mapped assessable units / total units; OR group counts once.
- PO/PSO: `sum(weight_ij * CO_i) / sum(weight_ij)` over COs with available attainment.
- Mapped weight coverage: available mapped weight / total mapped weight.
- Coverage status: `complete` when every mapped CO has attainment, `partial` when some mapped COs are missing, `unavailable` when none are available.

Limitations: indicative only; not NBA/NAAC; institution must validate mappings; synthetic evidence is labelled; faculty confirmation is required before maps enter analytics. Partial PO/PSO figures remain the weighted mean of available COs and must be read with the coverage status.

## 6. Contract compatibility

| Contract | Implementation | Compatibility |
|---|---|---|
| `rag.retrieve(course_id, query) -> [{chunk_id,text,source,page}]` | Same positional args; optional `institution_id`, `top_k` | Backward compatible when institution ownership is unambiguous; fails closed when ambiguous |
| `retrieve_ranked(..., mode=)` | Extra internal fields | Public `retrieve()` still strips to contract fields |
| `retrieve_authorized(principal, course_id, query)` | Uses principal institution and course enrolment | Preferred production path |
| `llm.complete(model, prompt, schema)` | P2 stub, not callable | Blocked |
| `sandbox.run(code, language, tests)` | P4 stub, not callable | Blocked |
| Question record fields | Present, plus review metadata | Compatible core; extra fields |
| `POST /assignments/{id}/documents` → `job_id` | Router returns `job_id` plus `document` | Extra payload; unmounted |
| `GET, PATCH /assignments/{id}/questions` | Implemented on ingest router | Unmounted; GET wraps contract fields plus `review` |
| `POST /questions/{id}/rewrite` → `job_id` | Returns `job_id` plus `proposal` | Extra payload; unmounted |
| `POST /questions/{id}/variants` → `job_id` | Returns `job_id` plus `batch` | Extra payload; unmounted |
| `GET /courses/{id}/gaps` → outcome summary | `GapService` + unmounted rag router | Unmounted; needs `institution_id` query |
| Error shape `{"error":{"code","message"}}` | P3 routers raise that envelope | P3 aligned; FastAPI default body is still `{"detail": <envelope>}` until P1 adds a handler |
| `/api/v1` prefix | Routers have no prefix | P1 mount responsibility |

Remaining response-contract decisions requiring P1 agreement:

1. Whether extra `document` / `proposal` / `batch` payloads may accompany `job_id`.
2. Whether GET questions may wrap contract fields with `review` metadata.
3. Whether P1 will install an exception handler so HTTP bodies are `{"error":{...}}` rather than FastAPI `{"detail":{"error":{...}}}`.
4. Whether production `retrieve()` callers must always pass `institution_id`, even though two-argument calls remain valid for unique ownership.
5. How `GET /courses/{id}/gaps` receives a trusted faculty principal instead of query `actor_id` / `actor_role`.

No P1/P2/P4 files were edited.

## 7. Phase 7 defect resolution

| Defect | Status | Evidence |
|---|---|---|
| Institution-less retrieve mixed campuses | Fixed | Ambiguous two-argument retrieve raises; scoped modes stay campus-local |
| Approved rewrite not invalidated | Fixed | Approved proposals and dependent variants become stale; history preserved |
| Invalid analytics inputs accepted | Fixed | Scores, max marks, and weights are rejected; missing evidence stays missing |
| Partial PO/PSO coverage hidden | Fixed | Coverage status, available/missing COs, and mapped weight coverage are reported |
| Error envelope mismatch | Fixed on P3 side | Routers emit the contract envelope; HTTP serialization still needs P1 |

## 8. Known limitations

- Real rewrite and mapping quality is unverified because P2 `llm.complete` is missing.
- Coding expected outputs cannot be executed until P4 `sandbox.run` exists.
- HTTP APIs cannot be mounted until P1 provides FastAPI and `app.main`.
- Faculty identity is caller-supplied until P1 auth exists.
- Durable documents, questions, rewrites, variants, and scores still live in local JSON.
- `rank-bm25` is listed but not installed; retrieval uses the local BM25 class.
- Day 9 rewrite-quality study and Day 10 demo-course pack are unfinished.
- Gap recommendations return top course hits; faculty must judge citation relevance.
- Some extracted questions still have empty outcomes or null type, for example parent headings such as `Answer the following`.
- FastAPI is not installed, so live HTTP error bodies were not exercised.
- Retrieval now treats lexical overlap as supporting evidence and uses an experimental BGE cosine threshold of 0.561 for zero-overlap natural-language queries. Evidence sufficiency remains unverified. Independent holdout showed that this experimental threshold is not a reliable sufficiency test.
- `iso-inst-2` asks Riverton for `DSA_SEARCH_P1`. Independent Riverton notes omit that token, so empty retrieve is the expected abstention.
- The preserved DSA acceptance paper declares 40 marks while the labelled item marks sum to 48. Approval now requires faculty acknowledgement of that warning.

## 10. Phase 8B acceptance remediation

Phase 8A standalone measurements are archived in `docs/p3_acceptance/phase8a/`. Phase 8B reran ingest, the original 50-query four-mode retrieval benchmark, question extraction, rewrite-to-variant generation, and class-gap analytics. Phase 8B details are archived in `docs/p3_acceptance/phase8b/P3_ACCEPTANCE_REPORT.md`.

| Defect | Status | Evidence |
|---|---|---|
| Rewrite citations failed a new top-k check | Fixed | Approved citations are validated against the current institution-scoped index. 9/9 variant scenarios kept the rewrite citation IDs |
| Debugging question split on `mid - 1.` | Fixed | Numeric markers after operators are not new questions. DSA F1 1.000 |
| Unsupported queries returned same-course chunks | Fixed | Content-token abstention. Original unsupported set 5/5 empty. Holdout unsupported detection 1.000 |
| Mock stripped injection markers and proposed | Fixed for marker cases | Direct and indirect probes raise `prompt_injection`. Real LLM resistance is untested |
| DSA declared 40 vs computed 48 | Open | After the split fix the preserved paper marks still sum to 48 |

Phase 8B local tests: `tests/p3` **117 passed**.

## 11. Final acceptance verification

Final verification reran ingest, the original 50-query four-mode retrieval benchmark, the 12-query holdout, question extraction, rewrite-to-variant generation, and class-gap analytics. It also added a marks-review gate, a separate corrected classification of `iso-inst-2`, and a 20-query paraphrase evaluation. Details remain in `docs/p3_acceptance/final_verification/`. Original 50-query labels and Phase 8B JSON remain unchanged.

| Check | Status | Evidence |
|---|---|---|
| DSA declared 40 vs computed 48 warning | Verified | `total_marks_mismatch`: declared 40.0, computed 48.0 |
| Extracted marks unchanged | Verified | DSA item marks identical before and after approval |
| Unresolved mismatch cannot bypass review | Fixed | Unacknowledged `approve_questions` raises `marks_review_required` |
| `iso-inst-2` classification | Reclassified separately | Riverton notes omit `DSA_SEARCH_P1`. Expected abstention. Original labels preserved |
| Original 50-query metrics | Preserved | Dense/hybrid/rerank Recall@5 0.978 |
| Corrected retrieval metrics | Recalculated | Dense/hybrid/rerank Recall@5 1.000. BM25 0.977 because `dsa-x1` still misses |
| Paraphrase overlap evaluation | Open defect | 20/20 supported paraphrases abstained in every mode. Threshold not retuned |
| Regression suite | Passed | `tests/p3` **119 passed** |

## 12. D9 semantic retrieval investigation and remediation

Investigation disabled the overlap filter and ranked the 20 synonym-heavy queries. Unfiltered rerank Recall@5 was 0.90. The old overlap filter then dropped Recall@5 to 0.000, so the failure originated in the final relevance filter. Precision@K for K=1 through 6 matched the labelling ceiling. Development queries calibrated a cosine floor of 0.561. BM25 now maps `indexes` to `index`.

| Check | Status | Evidence |
|---|---|---|
| Failure stage | Identified | Unfiltered paraphrase retrieval found most labelled passages |
| Cosine / FlashRank calibration | Measured | Development separated natural-language classes; FlashRank and margins overlapped |
| Paraphrase evaluation | Partial | Rerank Recall@5 0.850, false abstentions 1 |
| Independent holdout | Limitation | Supported Recall@5 0.800, unsupported detection 0.857 |
| BM25 `index`/`indexes` | Fixed | BM25 returned `dsa-searching.pdf` for query `index` |
| Regression suite | Passed | `tests/p3` **123 passed** |

P3 is not ready to freeze. Independent holdout showed that evidence sufficiency remains unreliable, and the external P1/P2/P4 blockers remain.

## 9. Outstanding integration tasks

See `docs/P3_HANDOVER.md` for the exact P1/P2/P4/P5 asks.

P3 should not claim production readiness until:

1. P1 mounts routers, auth, storage, queue, and tables.
2. P1 serializes the contract error envelope as the HTTP body.
3. P2 provides `llm.complete` and solver/retest reports.
4. P4 provides `sandbox.run`.
5. Production retrieve calls pass `institution_id` or a trusted principal.
6. A staging run uses BGE + Qdrant + FlashRank + real auth, not only the local P3 chains.
