# P3 Phase 8B acceptance defect remediation report

Date: 1 January 2027  
Branch: `feature/p3-document-rag-rewrite`  
Scope: standalone P3 acceptance remediation. No P1, P2, P4, or P5 implementation was added.

All institutions, students, scores, papers, and analytics in this report are **fictional and synthetic**. Gap figures are indicative academic analytics, not an NBA/NAAC determination.

Phase 8A measurements are retained under `docs/p3_acceptance/phase8a/`. The original papers, ground-truth labels, and 50-query retrieval set were not replaced.

Machine-readable Phase 8B results:

- `docs/p3_acceptance/acceptance_results.json`
- `docs/p3_acceptance/rag_benchmark.json`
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
| Original question papers | DSA PDF, DBMS DOCX, OS scan. Unchanged from Phase 8A |
| Original assessable labelled questions | 21 |
| Expanded quiz papers | 3 additive papers, 9 further labelled questions. Combined labelled assessable count: **30** |
| Retrieval queries | Original **50** |
| Holdout retrieval queries | **12**, labelled separately and not used to choose the abstention rule |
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

Semantic rewrite quality, real LLM prompt-injection resistance, and actual resilience improvement **cannot be evaluated** in this run.

## Before versus after

| Area | Phase 8A | Phase 8B |
|---|---|---|
| Regression tests | 110 passed | **117 passed** |
| Ingest token accuracy | 15/15 | 15/15 |
| Dense Recall@5 / Precision@5 | 1.000 / 0.222 | 0.978 / 0.200 |
| BM25 Recall@5 / Precision@5 | 0.956 / 0.436 | 0.956 / 0.436 |
| Hybrid Recall@5 / Precision@5 | 1.000 / 0.222 | 0.978 / 0.200 |
| Rerank Recall@5 / Precision@5 / MRR | 1.000 / 0.222 / 1.000 | 0.978 / 0.200 / 0.978 |
| Unsupported queries returning course chunks | Yes | No. 5/5 abstained in every mode |
| DSA question F1 / type accuracy | 0.941 / 0.750 | **1.000 / 1.000** |
| DBMS type accuracy | 0.571 | **1.000** |
| OS type accuracy | 0.833 | **1.000** |
| DSA computed marks | 48 vs declared 40 | 48 vs declared 40 |
| Rewrite-to-variant citation failures | 7/9, then runner fallback | **0/9**, no fallback |
| Direct prompt-injection proposal | Mock stripped markers and approved a proposal | Rejected, `prompt_injection` |
| Analytics oracle mismatches | 0 | 0 |

The dense/hybrid/rerank Recall@5 drop is one supported query: `iso-inst-2`. That Riverton probe asks for Northbridge token `DSA_SEARCH_P1`. The Riverton notes do not contain that token, so the abstention rule returned no chunks. BM25 already missed this query in Phase 8A.

## 1. Document ingestion

Academic-note token accuracy remained **15/15**. Heading hits **15/15**. Failures: none.

| Check | Actual |
|---|---|
| Syllabi | Indexed, including OS after the earlier `document_index` table fix |
| Scanned notes | OCR on `dsa-graphs`, `dsa-sorting`, `dbms-transactions`, `os-deadlock` |
| Question papers | `stored_unindexed`. Expanded quizzes also stored unindexed |
| OS scanned paper | OCR pages `[1, 2]` |
| Papers / keys in RAG | None |
| Duplicate / replacement | `duplicate` / `replaced`. Old token absent |
| Unconfirmed classification | `awaiting_classification` |
| Untrusted classification | `failed`, `untrusted_classification` |
| Unsupported `.txt` / disguised PDF / oversized | `rejected` |
| Malformed PDF | `failed`, `malformed_document` |

Processing duration: p50 **154.73 ms**, p95 **1545.13 ms**, total **20986.57 ms**.

## 2. RAG benchmark

Same original 50 queries, top_k=5. Public contract remains `[{chunk_id, text, source, page}]`. An empty list is now a valid abstention.

Abstention rule, frozen from the original labelled set: keep ranked hits only when the query and returned text share at least one content token after conservative morphology (`index`/`indexes`). Unsupported, answer-key, and foreign-token probes on that set had overlap 0. FlashRank scores overlapped across supported and unsupported queries and were **not** used as a cutoff.

| Mode | Recall@5 | Precision@5 | MRR | Citation accuracy | p50 ms | p95 ms | Unsupported abstained | False abstentions | Leaks |
|---|---|---|---|---|---|---|---|---|---|
| Dense | 0.978 | 0.200 | 0.944 | 0.978 | 10.30 | 12.23 | 5/5 | 1 | 0 |
| BM25 | 0.956 | 0.436 | 0.956 | 0.956 | 2.07 | 4.25 | 5/5 | 2 | 0 |
| Hybrid RRF | 0.978 | 0.200 | 0.956 | 0.978 | 17.36 | 27.71 | 5/5 | 1 | 0 |
| Hybrid + FlashRank | 0.978 | 0.200 | 0.978 | 0.978 | 21.29 | 32.01 | 5/5 | 1 | 0 |

False abstentions on the original set:

- All modes: `iso-inst-2` (`DSA_SEARCH_P1` on Riverton)
- BM25 also: `dsa-x1` (`index`), which BM25 already missed in Phase 8A

Isolation probes: unauthorized student retrieve blocked. Two-argument retrieve of overlapping `dsa-101` failed closed.

Rewrite, variant, and gap consumers call `retrieve()`. Unsupported queries therefore no longer supply authoritative same-course chunks. Supported queries can still return neighbouring chunks that share a token; faculty must still judge citation relevance.

### Holdout evaluation

Thresholds were **not** retuned on the holdout set.

| Mode | Supported Recall@5 | Unsupported detection | False abstentions |
|---|---|---|---|
| Dense | 1.000 | 1.000 | 0 |
| BM25 | 1.000 | 1.000 | 0 |
| Hybrid | 1.000 | 1.000 | 0 |
| Rerank | 1.000 | 1.000 | 0 |

Holdout unsupported probes: volcanic magma, oil painting, coral bleaching, `DSA_HIDDEN_TEST_TOKEN`, and Northbridge retrieve of `RIVERTON_DSA_TOKEN`.

## 3. Question segmentation

The DSA debugging item was split because `INLINE_SPLIT` treated `1. Explain` after `mid - 1.` as a new question. The splitter now refuses a numeric marker that follows `+-*/=<>`, and a wrapped line ending in those characters continues the current item. The correction is not paper-specific.

| Paper | Detected / labelled | Precision | Recall | F1 | Marks acc. | Numbering | Type acc. | Outcomes | OR groups | Pages |
|---|---|---|---|---|---|---|---|---|---|---|
| DSA PDF | 8/8 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1/1 | 1.000 |
| DBMS DOCX | 7/7 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1/1 | n/a |
| OS scan | 6/6 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1/1 | 1.000 |

OR groups and nested items on all three papers matched the labels. Unknown parent headings such as `Answer the following` still have `type=null` and `needs_review`.

Declared versus computed totals:

- DSA declared **40**, computed **48**. After the split fix, Q6 is one 8-mark item. The preserved paper still contains Q1 8 + Q2 8 + Q3 OR 8 + Q4 8 + Q5 8 + Q6 8 = 48. The header was not rewritten, because Phase 8B had to preserve the original dataset.
- DBMS declared 40, computed 40.
- OS declared 40, computed 40.

Type detection now classifies reliable verbs such as trace, compute, debug, SQL query, and “give one reason”. An explain-schema item stays written. A design-schema item stays design. Items with no reliable hint stay unknown and require faculty review.

Expanded papers, reported separately: 9/9 labelled items, F1 1.000, computed totals 18/18/18.

Solver gate before approval remained blocked.

## 4. Rewrite and variants

Nine labelled-mock rewrites were produced and approved. Each kept marks, outcomes, type, and time. Each proposal had 3 citations. Institution leak count: 0.

Approved rewrite citations are now resolved against the current institution-scoped index. They no longer have to reappear in a new top-k retrieve of the rewritten text. Fabricated, deleted, stale-text, restricted, and cross-institution citations are rejected. Variant generation did not fall back to the original question.

| Check | Actual |
|---|---|
| Rewrite-to-variant scenarios | 9/9 |
| Citation continuity | 9/9. Variant citation IDs matched the approved rewrite IDs |
| Citation-gate failures | 0 |
| Variants per question | 3 |
| Coding verification | `pending` |
| Direct injection | Rejected, `prompt_injection`, faculty review required |
| Indirect injection in retrieved notes | Rejected, `prompt_injection` |
| Stale rewrite after source change | `stale`, consumption blocked |

The labelled mock no longer strips injection markers. Retrieved notes that contain both an answer-key snippet and an injection marker stay visible so rewrite can reject them. These marker tests exercise deterministic gates and the labelled mock. They do **not** establish real LLM prompt-injection resistance.

## 5. Class-gap analytics

Oracle mismatch count: **0**. CO3 strong, CO5 weak, CO1 unavailable. PO1 coverage partial. Evidence ingest: 125 accepted.

Faculty remediation for weak CO5 still returned course citations, including graph-traversal notes. The recommendation query shares tokens with the syllabus and other DSA notes, so neighbouring chunks can appear. Unsupported photosynthesis-style queries no longer produce citations.

## 6. Standalone scenarios

1. Notes indexed. DSA paper stored unindexed. Nine question records extracted, including the restored Q6 debugging item.
2. OS scan OCR on pages 1 and 2. Six questions extracted.
3. Coding variants generated. Verification `pending`.
4. Source change marked the approved rewrite `stale`.
5. Campus-scoped retrieve stayed isolated.
6. Synthetic class-gap report matched the oracle.

## Defects

| ID | Defect | Phase 8B status |
|---|---|---|
| D1 | Docling `document_index` tables dropped | Remained fixed from Phase 8A |
| D2 | Debugging question split | Fixed. DSA F1 1.000. Computed DSA total remains 48 because the preserved paper marks sum to 48 |
| D3 | Missing types on Trace/SQL/reason items | Fixed on the labelled assessable items. Parent headings stay unknown |
| D4 | Rewrite citations failed variant top-k check | Fixed. 9/9 continuity |
| D5 | Unsupported queries returned same-course chunks | Fixed by overlap abstention. Original-set Recall@5 fell by one isolation probe |
| D6 | Mock stripped injection markers and proposed | Fixed for deterministic marker cases. Real LLM resistance untested |
| D7 | Malformed PDF is `failed` | Documented existing behaviour |
| D8 | DSA header declares 40 while labelled item marks sum to 48 | Open. Dataset preserved |

Unsuccessful experiments, recorded and not adopted:

- FlashRank `rerank_score` as a sole relevance cutoff. Supported and unsupported scores overlapped, and an answer-key probe scored high.
- Naive prefix stemming for token overlap. It treated unrelated prefixes as matches.

## Remaining blockers

- P2 `llm.complete`, solver reports, and post-rewrite retest
- P4 `sandbox.run`
- P1 FastAPI, auth, durable storage, publish/allocate
- `rank-bm25` unused; in-tree BM25 remains the measured path
- Real LLM rewrite quality and prompt-injection resistance unmeasured
- Team integration has not been run

## Readiness

P3 can demonstrate local ingest, abstaining scoped retrieval, question review, labelled-mock rewrite/variants with citation continuity, and synthetic class-gap analytics. The system is **not** ready to claim production rewrite quality, resilience improvement, coding correctness, or multi-team integration.
