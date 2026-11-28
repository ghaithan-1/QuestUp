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
## Final Integration Testing — November 28, 2026

### Automated Testing

Command:

`python -m pytest -q`

Result:

- 176 tests passed.
- 8 non-failing deprecation warnings.
- No failing tests.

### Static Analysis

Command:

`ruff check .`

Result:

- All checks passed.

### Formatting

Command:

`ruff format --check .`

Result:

- 45 files already formatted.

### Feature Verification

The automated test suite covers:

- Authentication and security
- Task creation and validation
- Task editing and deletion
- One-time and recurring task completion
- Long-term goals and subtasks
- XP scoring and progression
- Ranking thresholds
- Daily streaks and badges
- Group creation and membership
- Group invitations and authorization
- Database constraints
- Task completion integrity

### Final Code Coverage

Command:

`python -m pytest --cov=app --cov-report=term-missing --cov-report=xml`

Results:

- 176 automated tests passed.
- Overall application coverage: 93%.
- 786 executable statements measured.
- 56 statements not covered.
- Coverage XML report generated successfully.

Coverage includes authentication, task management, scoring,
ranking, streaks, achievements, groups, invitations,
and database-related functionality.