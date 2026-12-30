# AssessIQ

AI-resilient engineering assessment and competency intelligence.  
**TechFiesta '27** · Problem Statement **EE-03** · Team **tldr** (`DMEE348_tldr`)

**Status:** scaffolded for 5-member parallel development.

## Quick links
- [Master plan](docs/MASTER_PLAN.md)
- [Shared contracts](docs/CONTRACTS.md)
- [Folder ownership & anti-clash rules](docs/FOLDER_OWNERSHIP.md)
- [GitHub workflow](docs/GITHUB_WORKFLOW.md)
- **Team plans:**
  - [P1: Platform & Backend Lead](docs/team/P1.md) *(detailed execution plan)*
  - [P2: Assessment AI (Solvers & Marking)](docs/team/P2.md) *(detailed execution plan)*
  - [P3: Documents, RAG & Rewrite](docs/team/P3.md)
  - [P4: Student Verification (Viva & Code)](docs/team/P4.md)
  - [P5: Frontend, QA & Demo](docs/team/P5.md)

## Repository layout
```text
backend/
  app/
    main.py                 # P1 (thin router assembler)
    shared/                 # Shared contracts & interfaces (P1 approves)
    core/ auth/ db/ workflow/ export/   # P1
    llm/ solver/ marking/               # P2
    ingest/ rag/ rewrite/               # P3
    analysis/ viva/ sandbox/            # P4
  requirements/             # Split per owner: requirements-p1..p4.txt
  tests/                    # Split per owner: p1/ p2/ p3/ p4/
frontend/                   # P5 (Next.js + TypeScript)
tests/e2e/                  # P5 (Playwright E2E tests)
eval/                       # P2 (30-50 DSA benchmark & injection probes)
infra/                      # P1 (Docker, seed, local scripts, backup)
docs/                       # Plans, contracts, ownership, evaluation
.github/                    # CODEOWNERS, PR template, CI
```

See [docs/FOLDER_OWNERSHIP.md](docs/FOLDER_OWNERSHIP.md) before editing any file outside your assigned directories.
