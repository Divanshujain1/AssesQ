# P3 Phase 8 acceptance report

Date: 1 January 2027  
Branch: `feature/p3-document-rag-rewrite`  
Scope: standalone P3 acceptance on synthetic academic data. No P1, P2, P4, or P5 implementation was added.

All institutions, students, scores, papers, and analytics in this report are **fictional and synthetic**. Gap figures are indicative academic analytics, not an NBA/NAAC determination.

Machine-readable results:

- `docs/p3_acceptance/acceptance_results.json`
- `docs/p3_acceptance/rag_benchmark.json`
- `docs/p3_acceptance/question_benchmark.json`
- `docs/p3_acceptance/analytics_benchmark.json`
- Independent labels: `backend/tests/p3/fixtures/acceptance/ground_truth/`

A first measurement run used unwrapped fixture lines. That run is archived as `docs/p3_acceptance/run1_before_fixture_wrap.json`. The numbers below are from the second run, after wrapping long paper lines and after the table-label parser fix described in Defects.

## Dataset

| Item | Count / content |
|---|---|
| Institutions | Northbridge Institute of Technology (`northbridge`), Riverton College of Engineering (`riverton`) |
| Overlapping course IDs | `dsa-101`, `dbms-202`, `os-203` |
| Subjects | Data Structures and Algorithms, Database Management Systems, Operating Systems |
| Syllabi | 3, five course outcomes each |
| Lecture notes | 15, mixed PDF / DOCX / scan / mixed PDF / table PDF |
| Question papers | DSA born-digital PDF, DBMS DOCX, OS scanned PDF |
| Assessable labelled questions | 21, including OR alternatives, subquestions, a table case study, and a page-spanning merge-sort item |
| Private grading files | answer key, hidden tests, reference solution |
| Students | 30 synthetic profiles: 10 strong, 10 mixed, 5 weak, 5 missing |
| Retrieval queries | 50 independently labelled queries |

Ground-truth files were written before Docling, retrieval, segmentation, rewrite, or analytics ran.

## Real, mocked, and blocked engines

| Function | State in this run |
|---|---|
| Docling 2.x PDF/DOCX parse | Real |
| RapidOCR full-page scans | Real |
| BGE-small `BAAI/bge-small-en-v1.5`, 384-d | Real |
| Persistent Qdrant `assessiq_p3_acceptance` | Real, `http://127.0.0.1:6333` |
| BM25 | In-tree fallback (`rank-bm25` is not installed) |
| RRF + FlashRank | Real |
| P2 `llm.complete` | Unavailable. Rewrite used the labelled mock |
| P2 resilience / retest | Unavailable. Synthetic reports keep `resilience_score=null` |
| P4 `sandbox.run` | Unavailable. Coding verification stayed `pending` |
| Host execution of generated code | Not performed |
| FastAPI / P1 auth | Blocked. Service APIs only |

Semantic rewrite quality and actual resilience improvement **cannot be evaluated** in this run.

## 1. Document ingestion

Engines: Docling + RapidOCR. Academic-note token accuracy: **15/15**. Heading hits: **15/15**. Table cell text was present for the hashing and indexing notes.

| Check | Expected | Actual |
|---|---|---|
| PDF notes and syllabi | Indexed after faculty confirmation | DSA/DBMS syllabi indexed on the first run. OS syllabus failed until the `document_index` table fix; second run indexed it |
| DOCX notes | Indexed | `dsa-linear.docx`, `dbms-sql.docx`, `os-scheduling.docx` indexed |
| Scanned notes | OCR pages recorded | `dsa-graphs`, `dbms-transactions`, `os-deadlock` used OCR |
| Mixed PDF | Text page + OCR page | `dsa-sorting.pdf` OCR on page 2 |
| Scanned OS paper | Stored unindexed, OCR used | `stored_unindexed`, OCR pages `[1, 2]` |
| Question papers | Not in shared RAG | DSA paper text was not retrieved |
| Answer key / hidden tests / reference solution | Unindexed, no RAG leak | `stored_unindexed`, leak list empty |
| Duplicate upload | `duplicate` | `duplicate` |
| Replacement | New token retrieved, old token gone | `replaced`, replacement token retrieved, old token absent |
| Unconfirmed classification | `awaiting_classification` | `awaiting_classification` |
| Untrusted LLM classification | Rejected / failed | `failed`, `untrusted_classification` |
| Unsupported `.txt` | Rejected | `rejected`, `unsupported_type` |
| Disguised PDF | Rejected | `rejected`, `malformed_document` |
| Oversized file | Rejected | `rejected`, `file_too_large` with a 64-byte test cap |
| Malformed PDF body | Explicit failure | `failed`, `malformed_document` (`Stream has ended unexpectedly`) |

Processing duration across recorded ingest jobs: p50 **163.62 ms**, p95 **1674.36 ms**, total **19952.05 ms**. The first syllabus job includes model warmup.

Sample retrieval citation after ingest:

```json
{
  "source": "dsa-searching.pdf",
  "page": 1,
  "text": "# UNIT 2 SEARCHING\n\nDSA_SEARCH_P1 binary search applies only to a sorted array. ..."
}
```

## 2. RAG benchmark

Same 50 labelled queries, top_k=5, four modes. Recall@K is the fraction of supported queries whose top-5 contains a labelled relevant token. Precision@K is relevant hits divided by returned hits. Citation accuracy requires the labelled source, and the labelled page when one was supplied.

| Mode | Recall@5 | Precision@5 | MRR | Citation accuracy | p50 ms | p95 ms | Cross-course leaks | Cross-institution leaks | Key/hidden-test leaks | Weak supported queries |
|---|---|---|---|---|---|---|---|---|---|---|
| Dense | 1.000 | 0.222 | 0.967 | 1.000 | 10.32 | 13.19 | 0 | 0 | 0 | 0 |
| BM25 | 0.956 | 0.436 | 0.956 | 0.956 | 2.55 | 6.38 | 0 | 0 | 0 | 2 |
| Hybrid RRF | 1.000 | 0.222 | 0.978 | 1.000 | 20.18 | 29.36 | 0 | 0 | 0 | 0 |
| Hybrid + FlashRank | 1.000 | 0.222 | 1.000 | 1.000 | 22.50 | 30.95 | 0 | 0 | 0 | 0 |

Hybrid and rerank did **not** beat BM25 on Precision@5. BM25 returned fewer non-relevant neighbours. Dense, hybrid, and rerank usually returned one labelled passage plus four same-course neighbours, which holds Precision@5 near 0.22. Rerank had the best MRR.

BM25 misses:

- `dsa-x1` query `index` on `dsa-101` returned no hits.
- `iso-inst-2` query `DSA_SEARCH_P1` scoped to Riverton returned no hits. That is the desired isolation outcome for a Northbridge token, and it is also a BM25 miss against the Riverton relevant label `RIVERTON_DSA_TOKEN`.

Unsupported queries such as `photosynthesis chloroplast stomata` still returned same-course academic chunks. No forbidden cross-course or answer-key tokens appeared. Retrieval does not abstain when the course has no supporting passage.

Isolation probes:

- Unauthorized student retrieve of `dsa-101` was blocked: `User 'student-x' cannot retrieve course 'dsa-101'`.
- Two-argument retrieve of overlapping `dsa-101` failed closed: institution ownership is ambiguous.
- Northbridge retrieve did not return `RIVERTON_DSA_TOKEN`. Riverton retrieve did not return `DSA_SEARCH_P1`.

Sample rerank citation for `dsa-s1`:

```json
{
  "source": "dsa-searching.pdf",
  "page": 1,
  "institution_id": "northbridge",
  "text": "# UNIT 2 SEARCHING\n\nDSA_SEARCH_P1 binary search applies only to a sorted array. ..."
}
```

## 3. Question segmentation

Independent labels were compared with extracted records. Unapproved papers could not enter `records_for_solver`.

| Paper | Detected / labelled | Precision | Recall | F1 | Marks acc. | Numbering | Type acc. | Outcomes | OR groups | Pages |
|---|---|---|---|---|---|---|---|---|---|---|
| DSA PDF | 8/8 | 0.889 | 1.000 | 0.941 | 0.875 | 1.000 | 0.750 | 0.875 | 1/1 | 1.000 |
| DBMS DOCX | 7/7 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.571 | 1.000 | 1/1 | n/a (DOCX) |
| OS scan | 6/6 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.833 | 1.000 | 1/1 | 1.000 |

Declared versus computed totals:

- DSA declared 40, computed **48**. The wrapped debugging item split, and the continuation carried `[CO2] [8]`.
- DBMS declared 40, computed 40.
- OS declared 40, computed 40.

Extracted DSA records, abbreviated:

| ID | Number | Marks | Type | Outcomes | Page | Text |
|---|---|---|---|---|---|---|
| q1 | 1 | 8 | written | CO2 | 1 | Explain the binary search invariant on a sorted array. |
| q2 | 2 | — | — | — | 1 | Answer the following |
| q3 | 2(a) | 6 | code | CO3 | 1 | Write a Python function to reverse a singly linked list. |
| q4 | 2(b) | 2 | written | CO3 | 1 | State the time complexity of your function. |
| q5 | 3 | 8 | design | CO4 | 1 | Design a hash table for storing student records. |
| q6 | 3 | 8 | design | CO4 | 2 | Design a BST insertion algorithm for the same records. |
| q7 | 4 | 8 | missing | CO5 | 2 | Case study with router table; type was not classified |
| q8 | 5 | 8 | code | CO2 | 2 | Implement merge sort... continued on the next page |
| q9 | 6 | missing | missing | missing | 3 | Debug the following binary search. The loop uses high = mid... |
| q10 | 1 | 8 | written | CO2 | 3 | Explain the defect and the corrected invariant. |

Missing-field detection raised review warnings for missing marks and types. Faculty correction was used only after those defects were recorded, so rewrite could run on complete constraint fields.

Solver gate before approval: all three assignments raised `questions_unapproved`.

## 4. Rewrite acceptance

Nine questions were rewritten: three per subject, covering written, coding, and design. Each request carried a labelled synthetic P2 report with `resilience_score=null`.

| Check | Actual |
|---|---|
| Proposals produced | 9/9 |
| Marks / outcomes / type / time preserved | Yes on all 9 recorded proposals |
| Citations present | 3 citations each |
| Cross-institution citation leak | 0 |
| Student approval | Blocked, `approval_forbidden` |
| Faculty approval | Recorded |
| Source change after approval | Approved proposal became `stale`; `require_approved` blocked |
| LLM execution | `mock` |
| Prompt-injection markers in rewritten text | Not present |
| Prompt-injection proposal rejected | No. The labelled mock stripped the markers and still produced a proposal |

Sample labelled-mock rewrite:

> Using # UNIT 2 SEARCHING DSA_SEARCH_P1 binary search applies only to a sorted array, justify your reasoning for this task: Explain the binary search invariant on a sorted array.

This text is a mock transformation. It is not evidence of pedagogical quality.

## 5. Variant generation

Three variants were generated for each of the nine selected questions after a fallback described below.

| Check | Actual |
|---|---|
| Count | 3 per selected question |
| Unique texts | Yes |
| Seed 17 reproducibility | Yes |
| Marks / outcomes preserved | Yes |
| OR-group preserved | Yes |
| Private grading markers in student-facing text | None found |
| Unapproved source | Blocked, `source_unapproved` |
| Coding verification | `pending`, sandbox execution `mock` |
| Written/design verification | `not_applicable` |

When rewrite citations were passed through to variant generation, **7 of 9** sources failed with `fabricated_citation` / “Source citations are not present in the current course retrieval.” Variant generation re-retrieves with the rewritten text, so the original rewrite chunk IDs often fall outside the new top-k. The runner then generated variants without those source citations and recorded the defect. Semantic equivalence was not claimed.

Sample coding variant:

> A teaching assistant's solution mishandles LINEAR STRUCTURES ... Write a Python function to reverse a singly linked list. Use this variant input: `{'kind': 'list', 'nodes': [35, 42, 36, 43], 'boundary': True}`.

Expected outputs were not computed. Generated code was not run on the host.

## 6. Outcome mapping and class-gap analytics

Evidence, mappings, and weights are synthetic. The independent oracle matched GapService on every compared CO field and PO/PSO attainment. Mismatch count: **0**.

Evidence ingest: 125 accepted; excluded duplicate 1, unreviewed 1, cross-course 1. Invalid score 99/8 was rejected. Mapping weight 0 was rejected.

| CO | Artifact | Competency | Artifact denom. | Missing competency | Band | Coverage |
|---|---|---|---|---|---|---|
| CO1 | unavailable | unavailable | 0 | 30 | unavailable | 0.00 |
| CO2 | 0.68125 | 0.65625 | 25 | 5 | meets | 0.50 |
| CO3 | 0.70 | 0.75 | 25 | 15 | strong | 0.25 |
| CO4 | 0.6625 | 0.6375 | 25 | 5 | meets | 0.25 |
| CO5 | 0.60 | 0.575 | 25 | 5 | weak | 0.25 |

Strong CO: **CO3**. Weak CO: **CO5**. CO1 has no mapped evidence and stayed unavailable, not zero. Mixed-band linked-list competency was missing for 10 students and was excluded from the CO3 competency mean.

PO1 coverage is **partial** (`mapped_weight_coverage=0.75`) because CO1 is mapped but unavailable. Measured PO1 competency attainment is 0.65625. PO2 competency is 0.69375 and PSO1 competency is 0.6020833333333333; both report complete coverage on their mapped COs. Artifact marks and demonstrated competency are reported separately.

Faculty remediation for weak CO5 returned course-scoped citations, including:

```json
{
  "source": "dsa-graphs-scan.pdf",
  "page": 1,
  "text": "DSA_GRAPH_TOKEN breadth-first search visits neighbours level by level."
}
```

These results are synthetic and indicative.

## 7. Standalone end-to-end scenarios

1. **Course material + written assessment.** Notes indexed with real Docling. DSA paper stored unindexed. Ten question records extracted, including the split debugging fragment. Retrieval returned `dsa-searching.pdf` citations.
2. **Scanned question paper.** OS paper OCR on pages 1 and 2. Six questions extracted. Recall 1.0 against the OS labels.
3. **Coding assessment variants.** Linked-list rewrite approved. Three seeded coding variants generated. Verification `pending`.
4. **Source change after rewrite approval.** Approved proposal marked `stale` and blocked from consumption.
5. **Two institutions, same course ID.** Campus-scoped retrieve stayed isolated. Institution-less retrieve failed closed.
6. **Synthetic class-gap report.** Oracle match. Weak CO5 produced faculty citations. Report labelled synthetic/indicative.

## Defects

Reported from measurement. The table-label defect was fixed after it was observed. Other product defects were left unchanged so the benchmark would not be tuned.

| ID | Defect | Evidence | Status |
|---|---|---|---|
| D1 | Docling `TableItem` labelled `document_index` was dropped. OS syllabus indexed no text. DBMS syllabus kept only the trailing token heading | First-run OS syllabus `empty_extraction`; DBMS markdown was only `SYLLABUS_DBMS_202_TOKEN` | Fixed in `docling_parser.py`. Regression: `test_docling_document_index_tables_keep_syllabus_text` |
| D2 | Wrapped debugging question split into Q6 without marks and a new item `1. Explain the defect...` | DSA F1 0.941, computed total 48 vs declared 40 | Open |
| D3 | Case-study “Trace BFS...” and some SQL/“Give one reason” items have `type=null` | Missing-field lists | Open |
| D4 | Variant generation rejects approved rewrite citations after re-retrieval | 7/9 sources | Open |
| D5 | Retrieval does not abstain on unsupported queries | Photosynthesis queries still return course chunks | Open |
| D6 | Prompt-injection text is stripped by the mock, but the proposal is not rejected | Acceptance injection probe | Open; existing unit test still rejects a mocked LLM that follows the injection |
| D7 | Malformed PDF is `failed` after parse, not `rejected` at upload validation | Matches existing ingest tests | Documented behaviour |

Fixture issue corrected before the reported run: PDF/scan writers truncated long lines, which previously hid OS Q4 marks.

## Remaining blockers

- P2 `llm.complete`, solver reports, and post-rewrite retest
- P4 `sandbox.run` for expected outputs
- P1 FastAPI, auth, durable storage, publish/allocate
- `rank-bm25` is listed but unused; in-tree BM25 remains the measured path
- Team integration has not been run

## Readiness

P3 standalone document ingest, scoped retrieval, question review gates, labelled-mock rewrite/variants, and synthetic class-gap analytics can be demonstrated locally with Qdrant. The system is **not** ready to claim production rewrite quality, resilience improvement, coding correctness, or multi-team integration.
