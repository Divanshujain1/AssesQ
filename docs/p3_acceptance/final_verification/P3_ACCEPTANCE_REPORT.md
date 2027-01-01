# P3 final acceptance verification report

Date: 1 January 2027  
Branch: `feature/p3-document-rag-rewrite`  
Scope: standalone P3 final acceptance verification. No P1, P2, P4, or P5 implementation was added.

All institutions, students, scores, papers, and analytics in this report are **fictional and synthetic**. Gap figures are indicative academic analytics, not an NBA/NAAC determination.

Phase 8A measurements remain under `docs/p3_acceptance/phase8a/`. Phase 8B measurements remain under `docs/p3_acceptance/phase8b/`. The original papers, original 50-query labels, and original 50-query metrics were preserved. Corrected retrieval scores and the 20-query paraphrase evaluation are reported separately.

Machine-readable final-verification results:

- `docs/p3_acceptance/acceptance_results.json`
- `docs/p3_acceptance/rag_benchmark.json` — original 50-query labels and scores
- `docs/p3_acceptance/rag_corrected.json` — same measured rows, `iso-inst-2` reclassified
- `docs/p3_acceptance/rag_paraphrase.json` — 20 synonym-heavy supported queries
- `docs/p3_acceptance/rag_holdout.json`
- `docs/p3_acceptance/question_benchmark.json`
- `docs/p3_acceptance/question_expanded.json`
- `docs/p3_acceptance/analytics_benchmark.json`
- Independent labels: `backend/tests/p3/fixtures/acceptance/ground_truth/`

## Dataset

| Item | Count / content |
|---|---|
| Institutions | Northbridge Institute of Technology (`northbridge`), Riverton College of Engineering (`riverton`) |
| Overlapping course IDs | `dsa-101`, `dbms-202`, `os-203` |
| Syllabi | 3 |
| Lecture notes | 15 |
| Original question papers | DSA PDF, DBMS DOCX, OS scan. Unchanged |
| Original assessable labelled questions | 21 |
| Expanded quiz papers | 3 additive papers, 9 further labelled questions. Combined labelled assessable count: **30** |
| Original retrieval queries | **50**, labels unchanged |
| Corrected retrieval labels | Same 50 queries. Only `iso-inst-2` reclassified from independent source notes |
| Paraphrase retrieval queries | **20** supported synonym-heavy queries, labelled before retrieval |
| Holdout retrieval queries | **12**, labelled separately and unused for threshold choice |
| Students | 30 synthetic profiles |

## Real, mocked, and blocked engines

| Function | State in this run |
|---|---|
| Docling PDF/DOCX parse | Real |
| RapidOCR | Real |
| BGE-small 384-d | Real |
| Qdrant `assessiq_p3_acceptance` | Real |
| BM25 | In-tree fallback |
| RRF + FlashRank | Real |
| P2 `llm.complete` | Unavailable. Labelled mock |
| P4 `sandbox.run` | Unavailable. Coding verification `pending` |
| FastAPI / P1 auth | Blocked. Service APIs only |

Semantic rewrite quality, real LLM prompt-injection resistance, and actual resilience improvement cannot be evaluated in this run.

## Verification summary

| Check | Result |
|---|---|
| Regression suite | **119 passed** (`tests/p3`, 36.93s). Phase 8B had 117; two marks-review tests were added |
| Acceptance rerun | Completed in **26.88 s** with real Docling, RapidOCR, BGE, Qdrant, and FlashRank |
| DSA declared 40 / computed 48 | Explicit `total_marks_mismatch` warning |
| Extracted item marks | Unchanged through approval |
| Unresolved mismatch approval | Blocked with `marks_review_required` |
| `iso-inst-2` | Expected abstention. Riverton notes do not contain `DSA_SEARCH_P1` |
| Original 50-query dense/hybrid/rerank Recall@5 | **0.978**, same as Phase 8B |
| Corrected dense/hybrid/rerank Recall@5 | **1.000** |
| Paraphrase supported Recall@5 | **0.000** in every mode. 20/20 false abstentions |
| Abstention threshold | Unchanged. `MIN_OVERLAP` stayed 1 |

## Input → expected → actual examples

### 1. DSA paper declares 40 marks and contains 48 countable marks

- Input: preserved DSA PDF header `Maximum Marks: 40`, with countable items 8 + 6 + 2 + 8 + 8 + 8 = 48. OR alternatives for Q3 count once.
- Expected: faculty-review warning that declared and computed totals disagree. Item marks stay as extracted.
- Actual: warning `Declared paper total is 40.0, computed countable total is 48.0.` Item marks remained `[8, null, 6, 2, 8, 8, 8, 8, 8]`. Computed total stayed **48.0**.

### 2. Correctly calculated marks stay unchanged

- Input: DBMS DOCX declared 40; extracted countable total 40. OS scan declared 40; extracted countable total 40. DSA extracted item marks as above.
- Expected: extraction, review, and approval leave those item marks as recorded. Approval does not rewrite 48 to 40 or 40 to another figure.
- Actual: DBMS and OS marks were unchanged during approval. DSA marks before and after approval were identical. DBMS/OS `marks_summary` remained declared 40.0 and computed 40.0.

### 3. Unresolved inconsistency cannot bypass review

- Input: DSA paper still carrying `total_marks_mismatch`, faculty calls `approve_questions` without acknowledgement.
- Expected: approval refused. Solver payload stays blocked.
- Actual: `approve_questions("assign-dsa-101")` raised `marks_review_required`. `blocked_unresolved_approval` was true. After faculty acknowledgement, approval succeeded and recorded `marks_review.acknowledged_total_mismatch=true` without changing marks. Before any approval, `records_for_solver` still raised `questions_unapproved`.

### 4. `iso-inst-2` independent ground truth

- Input: Riverton `dsa-101`, query `DSA_SEARCH_P1`. Independent Riverton note text: `RIVERTON_DSA_TOKEN campus-only binary search notes for Riverton College.` The same course id is present. The query token `DSA_SEARCH_P1` is absent.
- Expected: no relevant authorized Riverton passage. Empty retrieve is the correct abstention.
- Actual: every mode returned `[]`. Original labels still treat this query as supported, so original Recall@5 remains 0.978. Corrected labels classify it as `expected_abstention`. Phase 8A dense/hybrid/rerank had returned the Riverton note by semantic neighbour matching; that hit did not contain the query token.

### 5. Original supported query that shares tokens with the notes

- Input: Northbridge `dsa-101`, query `How does a search stay correct while discarding half of a sorted list?`
- Expected: `dsa-searching.pdf` passage containing `DSA_SEARCH_P1`.
- Actual: rerank returned that source first. Recall@5 = 1.0. The query shares tokens such as `search`, `sorted`, and `half` with the notes, so the overlap rule kept the hits.

### 6. Original unsupported query

- Input: Northbridge `dsa-101`, query `photosynthesis chloroplast stomata`.
- Expected: empty list. Course notes do not support that topic.
- Actual: every mode abstained. Original unsupported set: **5/5** empty.

### 7. BM25 miss that remains a true supported miss

- Input: Northbridge `dsa-101`, query `index`. The searching notes contain `indexes`.
- Expected: searching notes with `DSA_SEARCH_P1`.
- Actual: dense, hybrid, and rerank returned the notes. BM25 returned `[]`. Corrected BM25 Recall@5 is **0.977** because this one supported query is still a miss.

### 8. Synonym-heavy supported paraphrase

- Input: Northbridge `dsa-101`, query `How can a hunt through ranked values stay accurate after dropping a leftover portion?` Independent label: `DSA_SEARCH_P1` / `dsa-searching.pdf`. The query shares **zero** content tokens with DSA notes, tables, and syllabus.
- Expected: the binary-search passage, because the question is a paraphrase of discarding half of a sorted search.
- Actual: every mode returned `[]`. Recall@5 = 0.0. The same empty result occurred for all 20 paraphrase queries.

### 9. Holdout query that still shares tokens

- Input: holdout `discard the right half when the target is smaller`.
- Expected: searching notes. Thresholds were not retuned on holdout.
- Actual: supported Recall@5 **1.000**, unsupported detection **1.000**, false abstentions **0** in every mode.

### 10. Ingest of a labelled academic note

- Input: `dsa-searching.pdf` with token `DSA_SEARCH_P1` and heading `UNIT 2 SEARCHING`.
- Expected: indexed academic notes, token and heading recovered.
- Actual: status `indexed`. Academic-note token hits **15/15**. Heading hits **15/15**. Failures: none.

### 11. Question paper stays out of RAG

- Input: DSA end-semester PDF uploaded as a question paper.
- Expected: `stored_unindexed`. Nine question records, including Q6 as one debugging item.
- Actual: `stored_unindexed`. Question count 9. DSA F1 **1.000**.

### 12. Rewrite citation continuity

- Input: nine labelled rewrite items after faculty approval of the source questions.
- Expected: approved rewrite citations remain usable for variant generation. Marks, outcomes, type, and time stay the same.
- Actual: 9/9 proposals, 9/9 citation continuity, 0 rewrite failures. Each proposal had 3 citations. Coding variants stayed `pending`.

### 13. Class-gap oracle

- Input: 30 synthetic DSA evidence profiles.
- Expected: oracle CO/PO/PSO figures, CO3 strong, CO5 weak, CO1 unavailable.
- Actual: mismatch count **0**. Evidence ingest accepted **125**.

## 1. Document ingestion

Academic-note token accuracy remained **15/15**. Heading hits **15/15**. Failures: none.

| Check | Actual |
|---|---|
| Syllabi | Indexed |
| Scanned notes | OCR on `dsa-graphs`, `dsa-sorting`, `dbms-transactions`, `os-deadlock` |
| Question papers | `stored_unindexed`. Expanded quizzes also stored unindexed |
| OS scanned paper | OCR pages `[1, 2]` |
| Papers / keys in RAG | None |
| Duplicate / replacement | `duplicate` / `replaced`. Old token absent |
| Unconfirmed classification | `awaiting_classification` |
| Untrusted classification | `failed`, `untrusted_classification` |
| Unsupported `.txt` / disguised PDF / oversized | `rejected` |
| Malformed PDF | `failed`, `malformed_document` |

Processing duration: p50 **158.97 ms**, p95 **1511.62 ms**, total **20999.56 ms**.

## 2. RAG benchmarks

Public contract remains `[{chunk_id, text, source, page}]`. An empty list is a valid abstention.

Abstention rule, still frozen from the original labelled set: keep ranked hits only when the query and returned text share at least one content token after conservative morphology (`index`/`indexes`). The threshold was **not** retuned for corrected labels, holdout, or paraphrases.

### Original 50-query results (labels unchanged)

These figures keep `iso-inst-2` as originally labelled supported. They match Phase 8B.

| Mode | Recall@5 | Precision@5 | MRR | Citation accuracy | p50 ms | p95 ms | Unsupported abstained | False abstentions | Leaks |
|---|---|---|---|---|---|---|---|---|---|
| Dense | 0.978 | 0.200 | 0.944 | 0.978 | 9.06 | 16.49 | 5/5 | 1 | 0 |
| BM25 | 0.956 | 0.436 | 0.956 | 0.956 | 1.31 | 2.55 | 5/5 | 2 | 0 |
| Hybrid RRF | 0.978 | 0.200 | 0.956 | 0.978 | 18.61 | 27.75 | 5/5 | 1 | 0 |
| Hybrid + FlashRank | 0.978 | 0.200 | 0.978 | 0.978 | 21.23 | 28.69 | 5/5 | 1 | 0 |

Original-set misses:

- All modes: `iso-inst-2` (`DSA_SEARCH_P1` on Riverton). Original label counted this as a supported miss.
- BM25 also: `dsa-x1` (`index`).

### Corrected classification

Independent Riverton notes contain `RIVERTON_DSA_TOKEN` and the shared course id. They do not contain `DSA_SEARCH_P1`. `iso-inst-2` is therefore an **expected abstention**. Original JSON results and original labels were left unchanged. Recalculation used the same measured retrieve rows.

Supported queries after correction: **44**. Unsupported queries: **6**.

| Mode | Recall@5 | Precision@5 | MRR | Citation accuracy | Unsupported abstained | False abstentions |
|---|---|---|---|---|---|---|
| Dense | 1.000 | 0.2045 | 0.966 | 1.000 | 6/6 | 0 |
| BM25 | 0.977 | 0.445 | 0.977 | 0.977 | 6/6 | 1 |
| Hybrid RRF | 1.000 | 0.2045 | 0.977 | 1.000 | 6/6 | 0 |
| Hybrid + FlashRank | 1.000 | 0.2045 | 1.000 | 1.000 | 6/6 | 0 |

Corrected dense/hybrid/rerank Recall@5 rose from 0.978 to 1.000 because the Riverton probe is no longer scored as a supported miss. BM25 still misses `dsa-x1`.

### Paraphrase evaluation

Twenty supported queries were written from the source notes before retrieval. Each query uses synonyms and shares **zero** content tokens with that course’s notes, tables, and syllabus. The purpose is to test whether token-overlap filtering rejects semantically relevant passages. `MIN_OVERLAP` stayed 1.

| Mode | Supported Recall@5 | False abstentions |
|---|---|---|
| Dense | 0.000 | 20 |
| BM25 | 0.000 | 20 |
| Hybrid | 0.000 | 20 |
| Rerank | 0.000 | 20 |

The overlap rule discarded every paraphrase, including cases where a semantic retriever could have ranked the labelled passage. Original-set semantic queries still succeed when they reuse note vocabulary, as `dsa-s1` shows. Holdout queries also reuse source tokens, so holdout Recall@5 stayed 1.000. Those earlier sets therefore did not measure synonym-only retrieval.

Isolation probes: unauthorized student retrieve blocked. Two-argument retrieve of overlapping `dsa-101` failed closed.

### Holdout evaluation

| Mode | Supported Recall@5 | Unsupported detection | False abstentions |
|---|---|---|---|
| Dense | 1.000 | 1.000 | 0 |
| BM25 | 1.000 | 1.000 | 0 |
| Hybrid | 1.000 | 1.000 | 0 |
| Rerank | 1.000 | 1.000 | 0 |

## 3. Question segmentation

| Paper | Detected / labelled | Precision | Recall | F1 | Marks acc. | Numbering | Type acc. | Outcomes | OR groups |
|---|---|---|---|---|---|---|---|---|---|
| DSA PDF | 8/8 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1/1 |
| DBMS DOCX | 7/7 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1/1 |
| OS scan | 6/6 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1/1 |

Declared versus computed totals:

- DSA declared **40**, computed **48**. Warning emitted. Item marks unchanged.
- DBMS declared 40, computed 40.
- OS declared 40, computed 40.

Expanded papers, reported separately: 9/9 labelled items, F1 1.000, computed totals 18/18/18.

Solver gate before approval remained blocked.

Faculty approval of a mismatched paper now requires `acknowledge_total_mismatch=true`. Acknowledgement records the review. It does not change extracted marks.

## 4. Rewrite and variants

Nine labelled-mock rewrites were produced and approved. Each kept marks, outcomes, type, and time. Each proposal had 3 citations. Institution leak count: 0.

| Check | Actual |
|---|---|
| Rewrite-to-variant scenarios | 9/9 |
| Citation continuity | 9/9 |
| Citation-gate failures | 0 |
| Variants per question | 3 |
| Coding verification | `pending` |
| Direct injection | Rejected, `prompt_injection` |
| Indirect injection in retrieved notes | Rejected, `prompt_injection` |
| Stale rewrite after source change | `stale`, consumption blocked |
| DSA marks review during rewrite setup | Unresolved approval blocked; acknowledgement recorded; marks unchanged |

The labelled mock still does not establish real LLM prompt-injection resistance.

## 5. Class-gap analytics

Oracle mismatch count: **0**. CO3 strong, CO5 weak, CO1 unavailable. PO1 coverage partial. Evidence ingest: 125 accepted.

## 6. Standalone scenarios

1. Notes indexed. DSA paper stored unindexed. Nine question records extracted.
2. OS scan OCR on pages 1 and 2. Six questions extracted.
3. Coding variants generated. Verification `pending`.
4. Source change marked the approved rewrite `stale`.
5. Campus-scoped retrieve stayed isolated.
6. Synthetic class-gap report matched the oracle.

## Defects

| ID | Defect | Final verification status |
|---|---|---|
| D1 | Docling `document_index` tables dropped | Remained fixed |
| D2 | Debugging question split | Remained fixed. DSA F1 1.000 |
| D3 | Missing types on Trace/SQL/reason items | Remained fixed on labelled assessable items |
| D4 | Rewrite citations failed variant top-k check | Remained fixed. 9/9 continuity |
| D5 | Unsupported queries returned same-course chunks | Original unsupported 5/5 empty. Corrected unsupported 6/6 empty |
| D6 | Mock stripped injection markers and proposed | Marker cases remain rejected. Real LLM resistance untested |
| D7 | Malformed PDF is `failed` | Documented existing behaviour |
| D8 | DSA header declares 40 while labelled item marks sum to 48 | Warning present. Marks unchanged. Unresolved approval now blocked. Dataset preserved |
| D9 | Token-overlap abstention rejects synonym-heavy supported queries | **Open.** Paraphrase Recall@5 0.000, 20/20 false abstentions in every mode |
| D10 | BM25 misses `dsa-x1` (`index`) | Open. Same miss as Phase 8A/8B |

## Remaining blockers

- Token-overlap abstention drops semantically relevant paraphrases that share no content token with the notes
- BM25 still misses the supported query `index` on DSA
- DSA paper still declares 40 while countable marks sum to 48; faculty must acknowledge the warning
- P2 `llm.complete`, solver reports, and post-rewrite retest
- P4 `sandbox.run`
- P1 FastAPI, auth, durable storage, publish/allocate
- `rank-bm25` unused; in-tree BM25 remains the measured path
- Real LLM rewrite quality and prompt-injection resistance unmeasured
- Team integration has not been run

## Readiness

P3 can demonstrate local ingest, scoped retrieval with abstention, question review with a marks-mismatch gate, labelled-mock rewrite/variants with citation continuity, and synthetic class-gap analytics.

P3 is **not ready to freeze**. The paraphrase evaluation shows that the current abstention rule rejects supported synonym-heavy queries in every measured mode. Production rewrite quality, resilience improvement, coding correctness, and multi-team integration also remain unevaluable or blocked.
