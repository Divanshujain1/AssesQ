# P3 handover: documents, RAG, rewrite, variants, outcomes

> Implementation branch: `feature/p3-document-rag-rewrite`  
> Implementation commit: `32f7f4fc81b0884fb7a16810e752ab1f6e6ba503`  
> P3 standalone acceptance and D9 semantic retrieval remediation are locally complete.  
> 123 regression tests passed.  
> The implementation is not yet merged into `main`.  
> Experimental relevance threshold: BGE cosine `0.561`. Evidence sufficiency remains unverified.  
> Multi-team integration and real LLM/sandbox verification remain pending.

P3 owns PDF/DOCX/OCR parsing, question records, hybrid retrieval, rewriting, equivalent variants, and indicative CO–PO–PSO class-gap analytics.

This handover describes the local P3 implementation after D9 semantic retrieval investigation and remediation on 1 January 2027. Multi-team integration remains outstanding.

## Architecture and module locations

```
backend/app/ingest/     Docling parse, OCR, classification, question segmentation
backend/app/rag/        Chunking, BGE/BM25, Qdrant/memory store, retrieve()
backend/app/rewrite/    Rewrite, variants, sandbox bridge, outcome mapping, gaps
backend/tests/p3/       P3 unit and integration tests
backend/data/           Local JSON/object stores; gitignored
```

| Concern | Service entry point |
|---|---|
| Ingest | `app.ingest.service.IngestionService` / `get_ingestion_service()` |
| Questions | `app.ingest.question_service.QuestionService` / `get_question_service()` |
| Retrieve | `app.rag.retriever.retrieve(course_id, query, institution_id=None)` |
| Authorized retrieve | `app.rag.retriever.retrieve_authorized(principal, course_id, query)` |
| Rewrite | `app.rewrite.service.RewriteService` / `get_rewrite_service()` |
| Variants | `app.rewrite.variant_service.VariantService` / `get_variant_service()` |
| Gaps | `app.rewrite.gap_service.GapService.course_gaps()` |

HTTP routers exist in `ingest/router.py`, `rewrite/router.py`, and `rag/router.py`. They currently resolve to `None` because FastAPI is not installed and `app.main` is a P1 stub.

## Local installation and startup

```bash
cd backend
python3.11 -m venv .venv
.venv/bin/pip install -r requirements/requirements-p3.txt
.venv/bin/pip install pytest
```

P3 tests:

```bash
cd backend
PYTHONPATH=. .venv/bin/pytest tests/p3 -q
```

Optional local Qdrant for the BGE path:

```bash
# Qdrant must already be reachable at QDRANT_URL, default http://127.0.0.1:6333
```

There is no P3 HTTP server to start until P1 mounts the routers.

## Environment variables and dependencies

| Variable | Default | Purpose |
|---|---|---|
| `RAG_STORE` | `memory` unless Qdrant URL/path is set | `memory` or `qdrant` |
| `QDRANT_URL` | unset | Remote Qdrant |
| `QDRANT_PATH` | unset | Local Qdrant path |
| `QDRANT_COLLECTION` | default collection | Isolate local/test collections |
| `RAG_EMBEDDING_BACKEND` | `bge` | `bge` or test-only `hash` |
| `RAG_ALLOW_HASH` | unset | Allow hash embeddings outside pytest |
| `RAG_ENABLE_FLASHRANK` | `true` | FlashRank rerank |
| `RAG_TOP_K` | `5` | Clamped to 4–6 |
| `RAG_INDEX_STAMP` | `backend/data/rag/index_stamp.json` | Embedding identity stamp |
| `INGEST_DATA_DIR` | `backend/data/ingest` | Local ingest registry |
| `REWRITE_DATA_DIR` | `backend/data/rewrite` | Rewrite proposals |
| `VARIANT_DATA_DIR` | `backend/data/variants` | Variant batches |
| `OUTCOME_DATA_DIR` | `backend/data/outcomes` | Outcome maps and evidence |
| `INGEST_SYNC_JOBS` | local default | Run ingest jobs inline |

Installed and used in Phase 7 verification: Docling 2.159.2, sentence-transformers, FlashRank, qdrant-client, pydantic 2.14.4, pytest 9.2.0.

Listed but not installed: `rank-bm25`. Retrieval uses the in-tree BM25 fallback.

Not installed: FastAPI.

## Working service interfaces

### `retrieve`

```python
retrieve(course_id: str, query: str, *, institution_id: str | None = None, top_k: int | None = None)
-> [{"chunk_id": str, "text": str, "source": str, "page": int | None}]
```

Two-argument calls remain valid when every indexed chunk for the course belongs to one institution. If two campuses share the same `course_id`, retrieve fails closed with `ValueError` unless `institution_id` is supplied.

Retrieve keeps the public chunk contract. Hits with content-token overlap are kept. Catalogue and identifier probes still need that overlap. On the BGE path, a zero-overlap natural-language query may keep hits when returned cosine meets the experimental relevance threshold 0.561. Callers must treat an empty list as insufficient evidence. Evidence sufficiency remains unverified: independent holdout showed that this experimental threshold is not a reliable sufficiency test.

Production callers should pass `institution_id` or use:

```python
retrieve_authorized(principal, course_id, query)
```

`retrieve_authorized` checks enrolment and always searches with `principal.institution_id`.

### Ingest

```python
IngestionService.submit(
    filename, data, course_id, institution_id, actor_id,
    declared_kind, classification_confirmed, confirmation_source,
    assignment_id=None, replace_doc_id=None,
) -> IngestResult
```

Academic notes/syllabus/textbook can be indexed after faculty-confirmed classification. Question papers, answer keys, and hidden tests stay unindexed.

### Questions

```python
QuestionService.extract_from_parsed(...)
QuestionService.patch_question(assignment_id, question_id, patch, actor_id=...)
QuestionService.approve_questions(assignment_id, actor_id=..., acknowledge_total_mismatch=False)
QuestionService.records_for_solver(assignment_id)  # blocked until approved
```

If extraction records `total_marks_mismatch`, approval raises `marks_review_required` until faculty passes `acknowledge_total_mismatch=true`. Acknowledgement records the review. Extracted item marks stay unchanged. PATCH `/assignments/{id}/questions` with `approve=true` forwards `acknowledge_total_mismatch`.

### Rewrite / variants / gaps

```python
RewriteService.propose(request) -> RewriteProposal
RewriteService.faculty_review(proposal_id, actor_id, actor_role, decision)
RewriteService.refresh_staleness(question_id, current_question)
RewriteService.require_approved(proposal_id)
VariantService.generate(request) -> VariantBatch
VariantService.faculty_review(...)
VariantService.refresh_staleness(question_id, current_fingerprint)
VariantService.student_records(batch_id)  # approved, non-stale, verified coding only
GapService.register_course_outcomes(...)
GapService.suggest_mapping(question)
GapService.confirm_mapping(...)
GapService.register_program_map(...)
GapService.ingest_evidence(...)
GapService.course_gaps(course_id, institution_id, ...)
```

When a source question revision changes, `refresh_staleness` marks matching rewrite proposals stale, including previously approved ones. Dependent variant batches are also marked stale. Historical rewritten text, citations, and `approved_by` remain on the stored records. Stale rewrites and variants cannot be approved, generated from, retested, or released as student records.

Publish and allocate remain P1-owned and raise from P3 services.

### Error envelope

P3 service errors expose:

```python
error.as_envelope()
# {"error": {"code": "...", "message": "...", "details": {...}?}}
```

Routers raise `HTTPException(detail=exc.as_envelope())`. After P1 mounts FastAPI, P1 should serialize that envelope as the HTTP body. FastAPI's default wrapper is `{"detail": {"error": ...}}`.

## Request/response examples

Academic upload result:

```json
{"status": "indexed", "indexed": true, "job_id": "job_..."}
```

Retrieve hit:

```json
{
  "chunk_id": "dsa-101:doc_...#p1:c0",
  "text": "Binary Search Notes ...",
  "source": "dsa-notes.pdf",
  "page": 1
}
```

Ambiguous institution-less retrieve:

```text
ValueError: Institution ownership for course 'dsa-101' is ambiguous; pass institution_id or use retrieve_authorized().
```

Question contract fields after extraction:

```json
{"id": "q1", "text": "Explain the binary search invariant on a sorted array.", "marks": 8, "time_minutes": 15, "outcomes": ["CO2"], "type": "written", "rubric": []}
```

Rewrite proposal, labelled mock:

```json
{
  "status": "needs_review",
  "llm_execution": "mock",
  "citations": [{"chunk_id": "dsa-101:...#p1:c0", "source": "dsa-notes.pdf", "page": 1}],
  "vulnerability_report": {"labelled_mock": true, "resilience_score": null}
}
```

Stale approved rewrite after source change:

```json
{"status": "stale", "approved_by": "faculty-1", "rewritten_text": "...historical text..."}
```

Coding variant before P4:

```json
{"verification_status": "pending", "sandbox_execution": "mock"}
```

Gap report excerpt, labelled fixture, partial PO coverage:

```json
{
  "labelled_fixture": true,
  "analytics_kind": "indicative_academic_analytics",
  "student_count": 2,
  "co_attainment": [
    {"outcome_id": "CO2", "competency_attainment": 0.55, "competency_denominator": 1, "missing_competency_count": 1, "band": "weak"}
  ],
  "po_attainment": [
    {
      "outcome_id": "PO1",
      "competency_attainment": 0.55,
      "coverage_status": "partial",
      "available_cos": ["CO2"],
      "missing_cos": ["CO3"],
      "mapped_weight_coverage": 0.6666666666666666
    }
  ]
}
```

Contract error:

```json
{"error": {"code": "stale_proposal", "message": "Stale proposals cannot be approved."}}
```

## Testing instructions

```bash
cd backend
PYTHONPATH=. .venv/bin/pytest tests/p3/test_ingest.py tests/p3/test_questions.py -q
PYTHONPATH=. .venv/bin/pytest tests/p3/test_rag_isolation.py tests/p3/test_rag_phase1_integration.py -q
PYTHONPATH=. .venv/bin/pytest tests/p3/test_rewrite.py tests/p3/test_variants.py tests/p3/test_outcomes.py -q
PYTHONPATH=. .venv/bin/pytest tests/p3/test_audit_defects.py -q
PYTHONPATH=. .venv/bin/pytest tests/p3 -q
```

Phase-1 Qdrant tests skip if `http://127.0.0.1:6333` is down. Hash embeddings are test-only.

Phase 7 local verification on 1 January 2027:

- `tests/p3`: **106 passed**
- Hash/memory P3-only E2E: completed
- BGE + Qdrant + BM25 + RRF + FlashRank P3-only E2E: completed

Phase 8B local verification on 1 January 2027:

- `tests/p3`: **117 passed**
- Standalone acceptance rerun: ingest 15/15, original 50-query retrieval, 12-query holdout, original papers plus expanded quizzes, 9/9 rewrite-to-variant citation continuity, analytics mismatches 0
- Phase 8A measurements remain in `docs/p3_acceptance/phase8a/`
- Rewrite still uses the labelled mock. Marker-based prompt-injection tests exercise deterministic gates only

Final acceptance verification on 1 January 2027:

- `tests/p3`: **119 passed**
- DSA declared 40 / computed 48 produced `total_marks_mismatch`. Unacknowledged approval raised `marks_review_required`. Item marks stayed unchanged
- Original 50-query metrics were preserved. Dense/hybrid/rerank Recall@5 remained **0.978**
- Independent Riverton notes contain no `DSA_SEARCH_P1`, so `iso-inst-2` is an expected abstention. Corrected dense/hybrid/rerank Recall@5 is **1.000**
- Separate 20-query paraphrase evaluation: supported Recall@5 **0.000**, false abstentions **20/20** in every mode. `MIN_OVERLAP` was not retuned
- Phase 8B measurements remain in `docs/p3_acceptance/phase8b/`
- Final verification measurements remain in `docs/p3_acceptance/final_verification/`
- That verification left D9 open because paraphrase Recall@5 was 0.000. Archived details: `docs/p3_acceptance/final_verification/`

D9 investigation and remediation on 1 January 2027:

- `tests/p3`: **123 passed**
- Unfiltered paraphrase rerank Recall@5 was **0.90**. The old overlap filter then produced Recall@5 **0.000**
- After remediation, rerank paraphrase Recall@5 is **0.850** with **1** false abstention
- Independent holdout rerank: supported Recall@5 **0.800**, unsupported detection **0.857**
- BM25 query `index` now retrieves `dsa-searching.pdf`
- Evidence sufficiency is not reliable. See `docs/P3_ACCEPTANCE_REPORT.md`

## Exact requirements from other owners

### P1

- Mount P3 routers under `/api/v1`.
- Provide FastAPI, auth/RBAC, and a trusted faculty principal with `institution_id` and enrolled `course_ids`.
- Provide `storage.upload_file`, `queue.enqueue`, worker dispatch, `documents` / `questions` / `rewrites` / `variants` / `jobs` tables.
- Own approve/publish/allocate and PDF export.
- Keep answer keys and hidden tests in the grading vault.
- Serialize P3 error envelopes as `{"error":{"code","message"}}` rather than leaving FastAPI's `detail` wrapper.
- Agree whether extra `document` / `proposal` / `batch` payloads may accompany `job_id`.
- Require production retrieve callers to pass `institution_id` or a principal. Two-argument retrieve remains a compatibility path only when course ownership is unique.

### P2

- Implement `llm.complete(model, prompt, schema) -> validated JSON`.
- Provide solver runs and assignment reports, including post-rewrite retest.
- Do not require P3 to compute resilience scores.
- Supply finalized artifact evidence if class-gap analytics should leave fixtures.
- Call `retrieve(..., institution_id=...)` or `retrieve_authorized(...)`. Do not rely on two-argument retrieve in multi-campus deployments.

### P4

- Implement `sandbox.run(code, language, tests) -> results`.
- Keep execution off the host.
- Supply finalized competency evidence separately from artifact marks.
- Own viva, practical, and personal roadmap. P3 only returns faculty remediation citations.
- Call retrieve with institution scope.

### P5

- Faculty screens for upload, classification confirmation, question correction, rewrite review, variant review, and class-gap view.
- Student screens consume only P1-assigned variant records.
- Show citations, mock/fixture labels, pending verification, stale status, and partial or unavailable attainment.
- Do not display answer keys, hidden tests, expected outputs, or reference solutions.

## Real, mocked, and blocked functionality

| Function | State |
|---|---|
| Docling PDF/DOCX parse | Real |
| RapidOCR | Real |
| Question segmentation and faculty correction | Local |
| BGE-small embeddings | Real |
| Qdrant persistence | Real when Qdrant is up |
| BM25 | Local fallback |
| RRF + FlashRank | Real when enabled |
| In-memory / hash RAG | Test and first E2E stand-in |
| Institution fail-closed retrieve | Local |
| Rewrite / mapping / written variants | Mock LLM |
| Coding parameter generation | Deterministic local |
| Expected-output verification | Mock pending; real path blocked |
| Retrieval abstention | Lexical overlap, catalogue-probe overlap, and a development-calibrated BGE cosine floor. Empty list is a valid contract response. Independent holdout showed the cosine floor is not a reliable sufficiency test |
| Marks mismatch review | Local gate; unresolved declared/computed disagreement blocks approval |
| Class-gap analytics | Labelled synthetic evidence |
| Partial PO/PSO coverage reporting | Local |
| HTTP APIs, auth, durable DB | Blocked on P1 |
| Solver retest and resilience | Blocked on P2 |

## Integration checklist

- [ ] P1 installs FastAPI and mounts ingest, rewrite, and rag routers
- [ ] P1 auth supplies institution and course enrolment; P3 stops trusting raw `actor_id`
- [ ] Every production retrieve call passes `institution_id` or a principal
- [ ] P1 storage/queue replace local adapters
- [ ] P1 serializes `{"error":{"code","message"}}` as the HTTP body
- [ ] P1 agrees extra `job_id` payloads and GET-questions review wrapping
- [ ] P2 `llm.complete` replaces labelled rewrite/mapping mocks
- [ ] P2 report/retest replaces the mock vulnerability report
- [ ] P4 `sandbox.run` verifies coding-variant expected outputs
- [ ] P2/P4 finalized evidence replaces labelled fixtures
- [ ] P5 consumes `GET /courses/{id}/gaps` and faculty review payloads, including stale and partial-coverage states
- [ ] Staging run uses BGE + Qdrant + FlashRank, not hash embeddings
- [ ] Faculty UI sends `acknowledge_total_mismatch` only after reviewing a declared/computed marks warning
- [ ] Retrieval evaluation includes synonym-heavy supported queries and difficult unsupported queries. D9 remediating raised rerank paraphrase Recall@5 to 0.850, and independent holdout still showed unreliable evidence sufficiency
