# P3 D9 semantic retrieval investigation and remediation report

> Implementation branch: `feature/p3-document-rag-rewrite`  
> Implementation commit: `32f7f4fc81b0884fb7a16810e752ab1f6e6ba503`  
> P3 standalone acceptance and D9 semantic retrieval remediation are locally complete.  
> 123 regression tests passed.  
> The implementation is not yet merged into `main`.  
> Experimental relevance threshold: BGE cosine `0.561`. Evidence sufficiency remains unverified.  
> Multi-team integration and real LLM/sandbox verification remain pending.

Date: 1 January 2027  
Branch: `feature/p3-document-rag-rewrite`  
Scope: standalone P3 D9 investigation and targeted retrieval remediation. No P1, P2, P4, or P5 implementation was added.

All institutions, students, scores, papers, and analytics in this report are **fictional and synthetic**. Gap figures are indicative academic analytics, not an NBA/NAAC determination.

Phase 8A measurements remain under `docs/p3_acceptance/phase8a/`. Phase 8B measurements remain under `docs/p3_acceptance/phase8b/`. Final-verification measurements remain under `docs/p3_acceptance/final_verification/`. The original papers, original 50-query labels, and prior benchmark JSON were preserved. Corrected retrieval scores, the 20-query paraphrase evaluation, and the new independent holdout are reported separately.

Machine-readable D9 remediation results:

- `docs/p3_acceptance/acceptance_results.json`
- `docs/p3_acceptance/rag_benchmark.json` — original 50-query labels and scores
- `docs/p3_acceptance/rag_corrected.json` — same measured rows, `iso-inst-2` reclassified
- `docs/p3_acceptance/rag_paraphrase.json` — 20 synonym-heavy supported queries
- `docs/p3_acceptance/rag_holdout.json`
- `docs/p3_acceptance/rag_independent_holdout.json`
- `docs/p3_acceptance/d9_investigation/`
- `docs/p3_acceptance/d9_remediation/`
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
| Development relevance queries | **9**, used only to calibrate the cosine floor |
| Independent holdout queries | **12**, labelled before retrieval and unused for calibration |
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
| Regression suite | **123 passed** (`tests/p3`, 41.64s). Four D9 regressions were added |
| Acceptance rerun | Completed in **32.49 s** with real Docling, RapidOCR, BGE, Qdrant, and FlashRank |
| DSA declared 40 / computed 48 | Explicit `total_marks_mismatch` warning |
| Extracted item marks | Unchanged through approval |
| Unresolved mismatch approval | Blocked with `marks_review_required` |
| `iso-inst-2` | Expected abstention. Riverton notes do not contain `DSA_SEARCH_P1` |
| Original 50-query dense/hybrid/rerank Recall@5 | **0.978** |
| Corrected dense/hybrid/rerank Recall@5 | **1.000** |
| Corrected BM25 Recall@5 | **1.000**. `dsa-x1` now matches `indexes` |
| Paraphrase supported Recall@5 after remediating | Rerank **0.850**. False abstentions **1/20** |
| Independent holdout rerank | Supported Recall@5 **0.800**. Unsupported detection **0.857** |
| Evidence sufficiency | **Not reliable.** Independent holdout crossed the development cosine floor in both directions |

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
- Actual after remediating: every mode, including BM25, returned `dsa-searching.pdf`. BM25 score **1.676**.

### 8. Synonym-heavy supported paraphrase

- Input: Northbridge `dsa-101`, query `How can a hunt through ranked values stay accurate after dropping a leftover portion?` Independent label: `DSA_SEARCH_P1` / `dsa-searching.pdf`. The query shares **zero** content tokens with DSA notes, tables, and syllabus.
- Expected: the binary-search passage, because the question is a paraphrase of discarding half of a sorted search.
- Actual after remediating: rerank returned `dsa-searching.pdf` first. Query-hit overlap remained 0. The cosine floor kept the hits.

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

Processing duration: p50 **153.52 ms**, p95 **1517.32 ms**, total **20845.54 ms**.

## 2. RAG benchmarks

Public contract remains `[{chunk_id, text, source, page}]`. An empty list is a valid abstention.

Abstention rule after D9 remediation: keep ranked hits when query and returned text share at least one content token after conservative morphology. Catalogue and identifier probes still require that overlap. On the BGE path, a zero-overlap natural-language query may keep hits when the maximum returned cosine is at least **0.561**. That floor is an **experimental relevance threshold**: the midpoint of development natural-language unsupported max cosine 0.516 and development paraphrase min cosine 0.606. Raw cosine and FlashRank scores are treated as uncalibrated ranking signals. Hash-backend tests keep the lexical rule. Evidence sufficiency remains **unverified**. Independent holdout crossed 0.561 in both directions, so the experimental threshold is not a reliable sufficiency test.

### D9 investigation: where the paraphrases failed

The 20 synonym-heavy queries were ranked with the overlap filter disabled. Dense Recall@5 was **0.90**, BM25 **0.80**, hybrid **0.95**, and FlashRank **0.90**. The same queries after the old overlap filter had Recall@5 **0.000**. Candidate retrieval and reranking therefore found most labelled passages. The failure originated in the final relevance filter.

True BGE cosine on those paraphrases ranged from **0.504** to **0.736**. Original and existing-holdout unsupported queries ranged from **0.440** to **0.685**. FlashRank scores for paraphrases sat near **1e-5**, similar to unsupported natural-language queries. A single FlashRank, margin, or top1–top2 gap cutoff could not separate the two classes.

### Precision@K investigation

Corrected supported queries: 43 of 44 have one labelled relevant chunk. Unfiltered and filtered Precision@K matched the theoretical ceiling at every K from 1 to 6: K=1 **1.000**, K=2 **0.511**, K=3 **0.341**, K=4 **0.256**, K=5 **0.205**, K=6 **0.170**. Recall@K was **1.000**.

At K=5, **175** retrieved hits were unlabelled: **4** neighbouring pages from the expected source and **171** other same-course sources. Inspection showed other DSA, DBMS, or OS topics, syllabi, and occasional neighbour pages such as `DSA_SEARCH_P2` beside `DSA_SEARCH_P1`. Those unlabelled hits are mostly passages that the labels do not mark as relevant to the query. Low Precision@5 is largely the labelling ceiling.

### Development calibration

Nine development queries were labelled from the source notes before scoring. Four supported paraphrases had zero content-token overlap. Unfiltered development Recall@5 was **0.75** because `d-os-1` ranked the memory passage outside the top 5. Supported top cosine ranged from **0.606** to **0.630**. Natural-language unsupported top cosine ranged from **0.440** to **0.516**. `ANSWER KEY TOKEN` reached cosine **0.598**, so catalogue probes still require overlap. Margin and FlashRank overlapped on the development set. The cosine floor **0.561** was chosen from these development figures only.

### Original 50-query results (labels unchanged)

These figures keep `iso-inst-2` as originally labelled supported.

| Mode | Recall@5 | Precision@5 | MRR | Citation accuracy | p50 ms | p95 ms | Unsupported abstained | False abstentions | Leaks |
|---|---|---|---|---|---|---|---|---|---|
| Dense | 0.978 | 0.200 | 0.944 | 0.978 | 9.92 | 55.20 | 5/5 | 1 | 0 |
| BM25 | 0.978 | 0.384 | 0.978 | 0.978 | 1.37 | 3.23 | 5/5 | 1 | 0 |
| Hybrid RRF | 0.978 | 0.200 | 0.956 | 0.978 | 16.69 | 41.50 | 5/5 | 1 | 0 |
| Hybrid + FlashRank | 0.978 | 0.200 | 0.978 | 0.978 | 19.23 | 61.22 | 5/5 | 1 | 0 |

Original-set misses:

- All modes: `iso-inst-2` (`DSA_SEARCH_P1` on Riverton). Original label counted this as a supported miss.

### Corrected classification

Independent Riverton notes contain `RIVERTON_DSA_TOKEN` and the shared course id. They do not contain `DSA_SEARCH_P1`. `iso-inst-2` is therefore an **expected abstention**. Original JSON results and original labels were left unchanged. Recalculation used the same measured retrieve rows.

Supported queries after correction: **44**. Unsupported queries: **6**.

| Mode | Recall@5 | Precision@5 | MRR | Citation accuracy | Unsupported abstained | False abstentions |
|---|---|---|---|---|---|---|
| Dense | 1.000 | 0.2045 | 0.966 | 1.000 | 6/6 | 0 |
| BM25 | 1.000 | 0.392 | 1.000 | 1.000 | 6/6 | 0 |
| Hybrid RRF | 1.000 | 0.2045 | 0.977 | 1.000 | 6/6 | 0 |
| Hybrid + FlashRank | 1.000 | 0.2045 | 1.000 | 1.000 | 6/6 | 0 |

Corrected dense/hybrid/rerank Recall@5 is 1.000 because the Riverton probe is scored as an expected abstention. Corrected BM25 Recall@5 is also 1.000 after singular/plural normalisation.

### Paraphrase evaluation

Twenty supported queries were written from the source notes before retrieval. Each query uses synonyms and shares **zero** content tokens with that course’s notes, tables, and syllabus. This set was unused for cosine-floor calibration.

| Mode | Recall@5 | Precision@5 | MRR | False abstentions | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| Dense | 0.850 | 0.170 | 0.750 | 1 | 44.57 | 58.61 |
| BM25 | 0.750 | 0.163 | 0.489 | 2 | 35.72 | 132.55 |
| Hybrid | 0.900 | 0.180 | 0.752 | 1 | 55.96 | 83.73 |
| Rerank | 0.850 | 0.170 | 0.567 | 1 | 49.91 | 66.48 |

Rerank misses: `p-os-7` abstained with max returned cosine **0.504**, below 0.561. `p-dbms-2` and `p-os-5` returned same-course hits that did not contain the labelled token; investigation had already placed those labelled passages at rank 6 before filtering.

Isolation probes: unauthorized student retrieve blocked. Two-argument retrieve of overlapping `dsa-101` failed closed.

### Existing holdout evaluation

| Mode | Recall@5 | Precision@5 | MRR | Unsupported detection | False abstentions | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|
| Dense | 1.000 | 0.200 | 1.000 | 1.000 | 0 | 10.72 | 54.11 |
| BM25 | 1.000 | 0.312 | 1.000 | 1.000 | 0 | 3.48 | 3.85 |
| Hybrid | 1.000 | 0.200 | 1.000 | 1.000 | 0 | 19.91 | 97.02 |
| Rerank | 1.000 | 0.200 | 1.000 | 1.000 | 0 | 24.49 | 80.64 |

### Independent holdout evaluation

Twelve new queries were labelled from the source notes before retrieval and unused for calibration. Four are zero-overlap paraphrases, one is a keyword query, and seven are unsupported, including near-domain, identifier, answer-key, and cross-institution probes.

| Mode | Recall@5 | Precision@5 | MRR | Unsupported detection | False abstentions | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|
| Dense | 0.800 | 0.160 | 0.800 | 0.857 | 1 | 39.41 | 49.69 |
| BM25 | 0.800 | 0.160 | 0.357 | 1.000 | 1 | 4.79 | 35.74 |
| Hybrid | 0.800 | 0.160 | 0.600 | 0.857 | 1 | 58.86 | 83.01 |
| Rerank | 0.800 | 0.160 | 0.433 | 0.857 | 1 | 51.20 | 64.01 |

Rerank details:

- `n-dbms-1` (`Which lookup route suits a highly pinpoint exact condition?`) abstained. Max returned cosine **0.554**, below 0.561. Unfiltered ranking had placed the labelled indexing passage at rank 2.
- `n-near` (`Boyce-Codd candidate key normalisation` on OS) returned OS chunks. Max returned cosine **0.567**, above 0.561. Unsupported detection therefore missed this near-domain query.
- Identifier, hidden-probe, photosynthesis, and Riverton-token queries abstained.

The independent holdout shows that the development cosine floor does not establish reliable evidence sufficiency. Supported and unsupported scores sit on both sides of 0.561 by a few thousandths.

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
| D5 | Unsupported queries returned same-course chunks | Original unsupported 5/5 empty. Corrected unsupported 6/6 empty. Independent near-domain query `n-near` still returned OS chunks |
| D6 | Mock stripped injection markers and proposed | Marker cases remain rejected. Real LLM resistance untested |
| D7 | Malformed PDF is `failed` | Documented existing behaviour |
| D8 | DSA header declares 40 while labelled item marks sum to 48 | Warning present. Marks unchanged. Unresolved approval now blocked. Dataset preserved |
| D9 | Token-overlap abstention rejects synonym-heavy supported queries | **Partially remediated.** Rerank paraphrase Recall@5 rose from 0.000 to 0.850. Independent holdout still false-abstained `n-dbms-1` and leaked `n-near`. Evidence sufficiency is not reliable |
| D10 | BM25 misses `dsa-x1` (`index`) | Fixed. Conservative singular normalisation. BM25 returned `dsa-searching.pdf` |

## Remaining blockers

- Evidence sufficiency remains unreliable for some synonym-heavy and near-domain queries
- DSA paper still declares 40 while countable marks sum to 48; faculty must acknowledge the warning
- P2 `llm.complete`, solver reports, and post-rewrite retest
- P4 `sandbox.run`
- P1 FastAPI, auth, durable storage, publish/allocate
- `rank-bm25` unused; in-tree BM25 remains the measured path
- Real LLM rewrite quality and prompt-injection resistance unmeasured
- Team integration has not been run

## Readiness

P3 can demonstrate local ingest, scoped retrieval with abstention, question review with a marks-mismatch gate, labelled-mock rewrite/variants with citation continuity, and synthetic class-gap analytics.

P3 is **not ready to freeze**. The independent holdout shows that the cosine floor does not reliably separate supported paraphrases from difficult unsupported queries. Production rewrite quality, resilience improvement, coding correctness, and multi-team integration also remain unevaluable or blocked.
