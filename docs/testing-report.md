# Testing evidence log

This file is a living record. Do not claim outcomes until commands are executed.

## Day 1

- Health check and route smoke tests
- SQLite model persistence and unique-membership constraint tests
- Password-hash test
- Ruff lint and format checks
- Bandit static scan
- CI workflow included; remote execution pending functional GitHub repository

### Verified local results (2026-11-20, Linux/Python 3.12)

- `flask --app run.py db migrate`: initial schema generated for eight tables.
- `flask --app run.py db upgrade`: completed successfully.
- `python -m pytest -v --cov=app --cov-report=term-missing`: **6 passed**, **99% foundation-code coverage** (144 statements, 1 missed). This is Day 1 code only, not full-system coverage.
- `ruff check .`: **passed**.
- `ruff format --check .`: **passed**.
- `bandit -r app -ll`: **0 medium/high findings**.
- GitHub-hosted CI: **not yet executed**; shared repository URL unavailable.