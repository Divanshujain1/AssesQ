# AssessIQ: 10-day master plan (Wed 30 Dec 2026 to Fri 08 Jan 2027)

## Goal
One complete flow, deployed: faculty uploads a paper → parse → AI solvers stress-test → rewrite → re-test → approve → publish variants → student submits → analysis → viva → practical/transfer → score → faculty review → final report.

## Team
| ID | Role | Plan | Backup for |
|---|---|---|---|
| P1 | Platform & Backend Lead | [open](team/P1.md) | P5 |
| P2 | Assessment AI (Solvers & Marking) | [open](team/P2.md) | P3 |
| P3 | Documents, RAG & Rewrite | [open](team/P3.md) | P2 |
| P4 | Student Verification (Viva & Code) | [open](team/P4.md) | P1 |
| P5 | Frontend, QA & Demo | [open](team/P5.md) | P4 |

## Checkpoints (everyone together)
| When | Must be true |
|---|---|
| Day 1 end | Contracts agreed and merged; everyone runs the repo |
| Day 5 end | Integration 1: upload → stress-test → submit works on real APIs (rough UI is fine) |
| Day 7 end | All features connected. **Feature freeze** |
| Day 8 end | Staging is deployed and the end-to-end test passes |
| Day 10 | v1.0 tagged, demo video recorded, rehearsed twice |

Daily 15-minute call: what I finished, what is next, what blocks me.

## Feature coverage (from the deck)
| Feature | Owner | Priority |
|---|---|---|
| Login, roles, courses, state machines, audit | P1 | Must |
| PDF/DOCX parsing, question records | P3 | Must |
| OCR for scanned papers | P3 | Should |
| AI-use policy per assignment + disclosure | P1, P5 | Must |
| Multi-LLM solving, grading, resilience score | P2 | Must |
| Hybrid RAG with citations | P3 | Must |
| Rewrite, re-test, faculty approval | P3, P2, P5 | Must |
| Equivalent variants + versioned rubric | P3, P1 | Must |
| PDF export | P1 | Should |
| Code/report analysis | P4 | Must |
| Adaptive viva (text) | P4 | Must |
| Voice (STT/TTS) | P4 | Could |
| Judge0 practical + transfer challenge | P4 | Must |
| Evidence marking, second-model check, override | P2, P5 | Must |
| Competency report + roadmap | P4, P5 | Must |
| Consent and data control, supervised mode | P4, P5 | Should |
| CO-PO-PSO class gap view | P3, P5 | Could |
| Evaluation on 30-50 questions | P2 | Should |

**Later, not in these 10 days:** LMS integration, NBA/NAAC reports, competency trend graph, multilingual viva, verified skill profiles, DBMS/electronics subjects.

**If you fall behind, cut in this order:** voice → class gap view → OCR → PDF export → support for languages other than Python. Never cut access control, the sandbox or faculty override.

## Risks to check on Day 1
| Risk | Plan |
|---|---|
| Judge0 self-hosting needs a privileged Linux setup and may not run on Render/Railway | Use a hosted Judge0 API, or a separate VM |
| Docling, embeddings, reranker and Whisper need more memory than small free tiers usually give | Run the worker on a bigger VM or a team laptop for the demo; check memory early |
| LLM cost and rate limits | Spending limit, caching, MOCK mode for development |
| Integration left to the end | Contracts on Day 1, integration on Day 5 |
| One person gets stuck | Say it the same day; the backup joins |

## One design point to settle on Day 1
The deck shows one state chain from Draft to Final. Build it as **two**: an assignment has one life, and each student submission has its own. See [CONTRACTS](CONTRACTS.md).
