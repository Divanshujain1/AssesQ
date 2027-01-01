# P3 acceptance dataset

This directory holds the Phase 8 synthetic academic dataset.

- `catalog` content is defined in `backend/tests/p3/acceptance/catalog.py`.
- Ground-truth labels are written to `ground_truth/` **before** the system is run.
- Document binaries are generated into `generated/` by:

```bash
cd backend
PYTHONPATH=. .venv/bin/python -m tests.p3.acceptance.generate
PYTHONPATH=. .venv/bin/python -m tests.p3.acceptance.run_acceptance
```

All institutions, students, scores, and papers are fictional. No real student records are used.

Institutions:

- `northbridge` — Northbridge Institute of Technology
- `riverton` — Riverton College of Engineering

Both institutions use overlapping course IDs `dsa-101`, `dbms-202`, and `os-203` so isolation can be tested.
