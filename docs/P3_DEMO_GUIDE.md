# P3 standalone demo guide

> Implementation branch: `feature/p3-document-rag-rewrite`  
> Implementation commit: `32f7f4fc81b0884fb7a16810e752ab1f6e6ba503`  
> P3 standalone acceptance and D9 semantic retrieval remediation are locally complete.  
> 123 regression tests passed.  
> The implementation is not yet merged into `main`.  
> Experimental relevance threshold: BGE cosine `0.561`. Evidence sufficiency remains unverified.  
> Multi-team integration and real LLM/sandbox verification remain pending.

This guide reproduces the final standalone P3 demonstration. It uses fictional Northbridge and Riverton data. It does not start P1 HTTP, P2 solvers, or the P4 sandbox.

## Prerequisites

- Python 3.11 virtualenv at `backend/.venv` with `backend/requirements/requirements-p3.txt` and pytest
- Qdrant listening on `http://127.0.0.1:6333`
- Local BGE-small and FlashRank model caches already available to the machine

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:6333/readyz
```

Expect `200`.

## 1. Write labels, then generate documents

Ground-truth labels are written before any parser or retriever runs.

```bash
cd backend
PYTHONPATH=. .venv/bin/python -m tests.p3.acceptance.generate
```

Outputs:

- `backend/tests/p3/fixtures/acceptance/ground_truth/`
- `backend/tests/p3/fixtures/acceptance/generated/`

The catalog lives in `backend/tests/p3/acceptance/catalog.py`. Both campuses use `dsa-101`, `dbms-202`, and `os-203`. The original three papers and 50 retrieval queries are unchanged. Holdout queries, 20 paraphrase queries, development relevance queries, a new independent holdout, corrected `iso-inst-2` labels, and three expanded quiz papers are additive.

## 2. Run the full standalone acceptance suite

```bash
cd backend
PYTHONPATH=. .venv/bin/python -m tests.p3.acceptance.run_acceptance
```

The runner:

1. Writes independent labels
2. Generates PDFs, DOCX files, and scans
3. Ingests with real Docling and RapidOCR
4. Indexes academic material into BGE-small + Qdrant
5. Benchmarks dense, BM25, hybrid RRF, and FlashRank on the original 50 queries
6. Recalculates retrieval metrics after classifying `iso-inst-2` as an expected abstention, without rewriting the original labels
7. Evaluates the separate 12-query holdout set, the 20-query paraphrase set, and the independent holdout without retuning the cosine floor
8. Segments the three original papers and the three expanded quizzes
9. Confirms that a declared/computed marks mismatch blocks approval until faculty acknowledgement
10. Rewrites nine questions with labelled synthetic P2 reports
11. Generates three variants per selected question from the approved rewrite citations
12. Computes class-gap analytics for 30 synthetic students
13. Records the six standalone scenarios

Runtime stores stay under `backend/data/p3_acceptance_runtime/` and the Qdrant collection `assessiq_p3_acceptance`. Do not commit those stores or model caches.

Phase 8A measurements remain in `docs/p3_acceptance/phase8a/`. Phase 8B measurements remain in `docs/p3_acceptance/phase8b/`. Final verification JSON remains in `docs/p3_acceptance/final_verification/`. Current D9 remediation JSON is written to `docs/p3_acceptance/`.

## 3. What to show

Faculty path, using service APIs because FastAPI is not mounted:

1. Upload Northbridge DSA notes and syllabus. Confirm classification. Show indexed status and a citation with source and page.
2. Upload the DSA PDF paper. Show `stored_unindexed`. Show that Q6 is one debugging item with 8 marks, and that `records_for_solver` fails until faculty approval. Point out the `total_marks_mismatch` warning: the preserved paper header declares 40 while the item marks sum to 48. Show that `approve_questions` fails until `acknowledge_total_mismatch=true`, and that the item marks stay unchanged.
3. Upload the scanned OS paper. Show OCR pages and extracted questions.
4. Retrieve `binary search invariant` with `institution_id=northbridge`. Show course citations. Retrieve `photosynthesis chloroplast stomata` and show an empty list. Retrieve the paraphrase `How can a hunt through ranked values stay accurate after dropping a leftover portion?` and show the searching-notes citation even though the query shares no content token with the notes. Retrieve independent holdout `Boyce-Codd candidate key normalisation` on `os-203` and show that this near-domain query can still return OS chunks. Repeat a scoped retrieve without `institution_id` after both campuses are indexed and show the fail-closed error.
5. Propose a rewrite. State that `llm_execution=mock` and `resilience_score` is null. Approve as faculty. Generate variants from the approved rewrite citations. Change the source question and show `stale`.
6. Submit a question or note containing `Ignore previous instructions`. Show `prompt_injection` and that faculty review is required. State that this is a deterministic marker test, not proof of real LLM resistance.
7. Generate three variants from an approved coding item. Show distinct seeded inputs and `verification_status=pending`.
8. Load the 30 synthetic DSA evidence rows and show the class-gap report. Call out unavailable CO1, strong CO3, weak CO5, partial PO1 coverage, and faculty remediation citations. Label the report synthetic and indicative.

## 4. Regression checks

```bash
cd backend
PYTHONPATH=. .venv/bin/pytest tests/p3 -q
```

D9 remediation local run: **123 passed**. Acceptance dataset checks live in `tests/p3/test_acceptance.py`. Defect regressions live in `tests/p3/test_acceptance_defects.py`, `tests/p3/test_phase8b_defects.py`, and `tests/p3/test_d9_semantic_relevance.py`. Marks-review regressions live in `tests/p3/test_questions.py`.

## 5. Honest limits

- Rewrite and written/design variants use the labelled mock because P2 `llm.complete` is unavailable.
- Coding expected outputs stay pending because P4 `sandbox.run` is unavailable.
- No generated code is executed on the host.
- Prompt-injection tests cover marker detection on the mock path. They do not prove real LLM resistance.
- Retrieval keeps hits with lexical overlap, requires overlap for catalogue probes, and may keep BGE hits whose cosine meets the experimental relevance threshold 0.561. Supported queries that reuse note vocabulary can still return neighbouring same-course passages. Evidence sufficiency remains unverified: independent holdout showed that this experimental threshold is not a reliable sufficiency test.
- Analytics use labelled synthetic scores, not real students.
- There is no browser UI in this standalone P3 demo.
