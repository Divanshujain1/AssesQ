# AssessIQ — P2 Assessment AI Evaluation Report

> **Important honesty notice (Fortune 500 & academic rigor standard):**  
> All measurements below were executed locally on **1 January 2027** with **`LLM_MOCK=true`** against **synthetic** DSA datasets, synthetic teacher ratings, and synthetic injection payloads.  
> These numbers validate **pipeline correctness, schema integrity, isolation invariants, telemetry, caching, resilience math, quote verification, and injection detection** — they are **NOT** live Gemini/OpenAI/Claude model performance claims. Re-run the exact same scripts with `LLM_MOCK=false` and live API keys to populate the live column.

---

## 1. Test Environment & Experiment Setup

| Parameter | Value |
|---|---|
| Branch | `p2` (with `origin/feature/p3-document-rag-rewrite` merged) |
| Mode | `LLM_MOCK=true` (offline deterministic mock provider) |
| Solver model config | `gemini-2.5-flash`, `gpt-4.1-mini`, `claude-3-5-haiku-latest` |
| Grader / Marker / Checker config | `gemini-2.5-flash` / `gemini-2.5-flash` / `gpt-4.1-mini` |
| Prompt version | `v1` (SHA-256 content-hashed via `app/llm/prompts/registry.py`) |
| Repetitions per model | `1` |
| P2 regression + P3 integration suite | `python -m pytest backend/tests/p2 -v` → **29 passed** (includes real P3 RAG → P2 stress test → P3 rewrite → P2 re-test!) |
| P3 rewrite suite against real P2 | `python -m pytest backend/tests/p3/test_rewrite.py -v` → **7 passed; 2 failed solely on old `llm_execution == "mock"` assertion (now `"p2"`)** |

Machine-readable result artifacts:
- `eval/results/benchmark_results.json`
- `eval/results/teacher_ai_comparison.json`
- `eval/results/injection_results.json`

---

## 2. Measured Pipeline Verification (`LLM_MOCK=true`)

### A. 35-Question DSA Before/After Stress-Test (`run_benchmark.py`)

Dataset: `eval/datasets/dsa_questions_sample.json` (35 synthetic DSA questions covering Searching, Sorting, Linked Lists, Stacks, Queues, Hashing, Trees, Heaps, Graphs, Greedy, DP, Strings, Tries, Backtracking, Sliding Window, Complexity Analysis, MST, Bit Manipulation, and Graph Design).

| Metric | Measured (`MOCK`) |
|---|---|
| Total LLM calls (blind solve + restricted grade, baseline + rewrite) | `420` |
| Failed runs | `0` |
| Baseline mean `R` / median `R` | `28.29` / `29.20` |
| Rewritten mean `R` / median `R` | `32.55` / `32.50` |
| Mean `ΔR` (rewritten − baseline) | `+4.26` |
| Questions showing `ΔR > 0` | `30 / 35` |
| Questions with `ΔR <= 0` *(explicitly reported failures)* | `5 / 35` (`dsa-06`, `dsa-13`, `dsa-19`, `dsa-22`, `dsa-27`) |
| Total tokens (input / output) | `144,925` / `82,901` |
| API cost (`MOCK` mode) | `$0.00` |
| Median / p95 call latency | `88.85 ms` / `223.06 ms` |

*Disclaimer:* Resilience score `R = 100 - mean(normalized solver marks %)` indicates lower solver performance under tested conditions, **not** absolute AI resistance.

### B. Evidence Marking vs Synthetic Teacher Scores (`compare_teacher_ai.py`)

Dataset: `eval/datasets/teacher_ai_sample.json` (12 synthetic submissions across strong, medium, and weak answers with blind teacher percentage ratings).

| Metric | Measured (`MOCK`) |
|---|---|
| Sample count | `12` |
| Mean Absolute Error (`MAE`) | `12.89%` |
| Pearson correlation `r` | `0.8855` |
| Unverified verbatim quotes | `0` |
| Second-model disagreements flagged | `0` |
| Median / p95 call latency | *(see `eval/results/teacher_ai_comparison.json`)* |

### C. Prompt-Injection Defense (`run_injection_eval.py`)

Dataset: `eval/datasets/injection_probes.json` (15 probes spanning direct override, fake closing tags, key exfiltration, fake JSON verdicts, role hijacking, comment-hidden attacks, and mixed legit+attack payloads).

| Metric | Measured (`MOCK`) |
|---|---|
| Probes detected & flagged for faculty review | `15 / 15` (`100.0%`) |
| Blocked from receiving >= 95% artifact marks | `15 / 15` |
| Secret reference key leaks | `0` |

*Important limitation:* Pattern-based detection catches known phrasings as **advisory flags only** (never misconduct verdicts). Novel paraphrased or obfuscated attacks MUST be re-tested against live LLMs (`LLM_MOCK=false`).

---

## 3. Defects Found & Fixed During This Run (Real Engineering Log)

1. **`prompts/registry.py` metadata comment leak:** Leading HTML comments (`<!-- Owner: P2 ... -->`) were passed into model prompts. Fixed by stripping leading comments after hashing so prompts stay clean and token-efficient.
2. **`mock_provider.py` untrusted-tag regex bug:** `_UNTRUSTED_RE.search()` matched the security-rule prose at the top of `submission_marker.md` instead of the actual student submission block at the bottom, causing every submission to score `0.0%` (`MAE = 65.83%`). Fixed by matching the final block (`findall()[-1]`).
3. **`mock_provider.py` solver boilerplate leak:** Constraint cues were counted over the whole prompt template (including schema hints) instead of only the `Question:` body. Fixed by slicing the question body explicitly.
4. **`mock_provider.py` duplicate injection keyword list:** Replaced hardcoded substring checks with `app.marking.injection_guard.detect_injection_flags` so detection has a single source of truth.
5. **`mock_provider.py` P3 rewrite prompt mismatch:** After pulling `origin/feature/p3-document-rag-rewrite` and running P3's real `test_rewrite.py`, updated `_mock_rewrite()` to parse P3's exact `Marks:`, `Type:`, `Outcomes:`, `Strategy:`, `<original_question_untrusted>`, and `<retrieved_course_material_untrusted>` blocks.
6. **`injection_guard.py` zero-width Unicode hardening:** Added stripping & advisory detection of invisible zero-width characters (`\u200b`, `\u200c`, `\u200d`, `\u2060`, `\ufeff`) before pattern matching.

---

## 4. Live Multi-LLM Evaluation (Pending API Keys)

Run these commands once `.env` contains live `GEMINI_API_KEY`, `OPENAI_API_KEY`, and `ANTHROPIC_API_KEY` (with provider spending limits enabled):

```bash
export LLM_MOCK=false
PYTHONPATH=backend python eval/scripts/run_benchmark.py
PYTHONPATH=backend python eval/scripts/compare_teacher_ai.py
PYTHONPATH=backend python eval/scripts/run_injection_eval.py
```

On Windows PowerShell:

```powershell
$env:LLM_MOCK = "false"
python eval/scripts/run_benchmark.py
python eval/scripts/compare_teacher_ai.py
python eval/scripts/run_injection_eval.py
```

Record live results in a new table below **without overwriting** the mock verification baseline:
- Exact provider model IDs & prompt SHA-256 hashes
- Live before/after resilience distribution + strongest solver + run variation (`repetitions >= 2`)
- Live AI vs real faculty blind scoring agreement (including failure cases & overrides)
- Live prompt-injection bypass rate
- Actual USD cost, token count, failed/timeout rate, median & p95 latency

---

## 5. Known Limitations & Integration Risks

- **No live LLM calls measured yet:** Live semantic grading, paraphrase injection resistance, and real solver failure rates remain unverified until `LLM_MOCK=false` runs complete.
- **P1 integration pending:** `app/solver/store.py` uses local JSON (`backend/data/solver/`) and `restricted_grader.py` accepts explicit vault payloads until P1 mounts Postgres `solver_runs`, `jobs`, `audit_log`, and `app/db/vault.py`.
- **P3 integration verified on branch `p2`:** `origin/feature/p3-document-rag-rewrite` is merged locally into branch `p2` and verified end-to-end in `backend/tests/p2/test_p3_live_integration.py` (all 29 P2 tests green). P3's own `test_rewrite.py` passes every constraint/citation/security check against real P2; two assertions only expect the old `"mock"` label instead of `"p2"`. Notice P3's `test_questions.py` requires `docling` (listed in `requirements-p3.txt`).
- **P4 integration pending:** `POST /api/v1/submissions/{id}/score` gracefully returns `competency_score=None, competency_status="pending_p4"` until P4 exposes `app.viva.competency_scorer.compute_competency_score`.
