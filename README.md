
# QuestUp

QuestUp is a gamified task and goal management web application developed for CIS 553 — Software Engineering at the University of Michigan-Dearborn.

## Team Members

- Anthony Ghaith
- Abhinav Suresh

## Project Overview

QuestUp helps users organize tasks, track goals, and stay motivated through difficulty-based points, rankings, streaks, achievements, and private group leaderboards.

## Technology Stack

- Backend: Python, Flask
- Frontend: HTML, CSS, JavaScript, Jinja2
- Database: SQLite, SQLAlchemy
- Database Migrations: Flask-Migrate
- Authentication: Flask-Login
- Testing: pytest, pytest-cov
- Static Analysis: Ruff, Bandit
- Containerization: Docker, Docker Compose
- CI/CD: GitHub Actions

## Current Development Status

The planned core functionality has been implemented.

### Implemented Features

- User registration, login, and secure logout
- Password hashing and input validation
- CSRF protection for state-changing requests
- Task creation, modification, completion, and deletion
- Optional task deadlines
- Completion of one-time tasks with or without deadlines
- Daily, weekly, monthly, and selected-weekday recurring tasks
- Long-term goals with short-term subtasks
- Difficulty-based XP with priority bonuses
- Protection against duplicate and pre-creation task completions
- Six achievement ranks and XP progression tracking
- Daily streak tracking
- Permanent streak milestone badges
- Dashboard statistics and task scheduling
- Private group creation and membership management
- Group invitation codes
- Direct group invitations with acceptance and rejection
- Lifetime XP group leaderboards
- SQLite database migrations
- Automated tests and static analysis
- Docker containerization
- GitHub Actions continuous integration

### Final Scope Decisions

- Group leaderboards display lifetime XP only.
- Daily and weekly leaderboard views are excluded from the final scope.
- Email verification is deferred.
- Group XP includes points earned before joining a group.

### Verification Status

- 176 automated tests passed locally.
- Ruff linting passed.
- Ruff formatting passed.
- Final Docker, security, database, and CI verification is pending.


## Local Development Setup

### Prerequisites

- Python 3.11 or newer
- Git
- pip
- A terminal or command-line interface

### 1. Clone the Repository

```bash
git clone https://github.com/ghaithan-1/QuestUp.git
cd QuestUp
```

### 2. Create a Virtual Environment

```bash
python3 -m venv .venv
```

Activate the environment.

macOS/Linux:

```bash
source .venv/bin/activate
```

Windows:

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements-dev.txt
```

This installs Flask, SQLAlchemy, Flask-Migrate, Flask-Login, pytest, Ruff, Bandit, and the other project dependencies.

### 4. Configure Environment Variables

Create a `.env` file using the provided example:

```bash
cp .env.example .env
```

Generate a secure secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the generated value into the `SECRET_KEY` field in `.env`.

Example:

```env
SECRET_KEY=your-generated-secret-key
DATABASE_URL=
```

The application uses SQLite by default when `DATABASE_URL` is not specified.

The `.env` file must not be committed to GitHub.

### 5. Initialize the Database

Run:

```bash
flask --app run.py db upgrade
```

This applies the database migrations and creates the necessary tables.

Run the same command after pulling changes that introduce new database migrations.

### 6. Start the Application

```bash
flask --app run.py run --debug
```

Open the application at:

http://127.0.0.1:5000

The development server supports automatic reloading when source files change.

Debug mode should not be used for production deployment.

---

## Docker Setup

QuestUp supports containerized deployment using Docker and Docker Compose.

### Prerequisites

- Docker Desktop
- Docker Compose

Ensure Docker Desktop is running before executing Docker commands.

### 1. Configure Environment Variables

Create a `.env` file if one does not already exist:

```bash
cp .env.example .env
```

Generate and configure a secure `SECRET_KEY`.

### 2. Build the Docker Image

```bash
docker compose build
```

### 3. Start the Application

```bash
docker compose up -d
```

The application runs inside a container using Gunicorn.

### 4. Apply Database Migrations

```bash
docker compose exec questup flask --app run.py db upgrade
```

### 5. Verify Container Status

```bash
docker compose ps
```

The `questup-app` container should show a running status.

### 6. Access QuestUp

Open:

http://127.0.0.1:8080

### 7. Verify Application Health

```bash
curl -i http://127.0.0.1:8080/health
```

Expected HTTP response:

```text
HTTP/1.1 200 OK
```

Expected JSON:

```json
{
  "application": "QuestUp",
  "status": "ok"
}
```

### 8. Stop the Application

```bash
docker compose down
```

The application's SQLite database is stored in the mounted `instance` directory and is preserved when the container is stopped.

---

## Automated Testing

QuestUp uses pytest for automated testing.

The test suite covers:

- User registration and authentication
- Password hashing and validation
- CSRF protection
- Task creation and modification
- Task completion and deletion
- Deadlines and recurring tasks
- Long-term goals and subtasks
- XP scoring and ranking progression
- Daily streaks and achievements
- Group creation and membership
- Group invitations and authorization
- Database integrity
- Task completion and XP integrity

### Run All Tests

```bash
python -m pytest -v
```

For a shorter summary:

```bash
python -m pytest -q
```

### Generate Code Coverage

```bash
python -m pytest --cov=app --cov-report=term-missing --cov-report=xml
```

This generates a coverage report in the terminal and creates `coverage.xml`.

### Final Verified Testing Results

As of November 28, 2026:

- 176 automated tests passed.
- Overall application code coverage: 93%.
- 786 application statements measured.
- 730 statements covered.
- 56 statements not covered.

Additional testing details are documented in `docs/testing-report.md`.

---

## Static Analysis

QuestUp uses Ruff for linting and formatting and Bandit for Python security analysis.

### Ruff Linting

```bash
ruff check .
```

### Ruff Formatting

```bash
ruff format --check .
```

To format source files automatically:

```bash
ruff format .
```

### Bandit Security Scanning

```bash
bandit -r app -ll
```

The final local security scan reported no medium- or high-severity findings.

---

## Continuous Integration

QuestUp uses GitHub Actions to automatically validate code changes.

The workflow is defined in:

`.github/workflows/ci.yml`

The CI pipeline runs on:

- Pull requests targeting `main`
- Pushes to `main`
- Manual workflow dispatch

### CI Validation Steps

1. Check out the repository.
2. Configure Python.
3. Install development dependencies.
4. Run Ruff linting.
5. Run Ruff formatting verification.
6. Run Bandit security analysis.
7. Execute automated tests.
8. Generate and upload code coverage evidence.

Pull requests should pass all required CI checks before being merged into `main`.

---

## Project Architecture

QuestUp follows a Flask application-factory architecture.

The application separates responsibilities into:

- `app/routes/` — HTTP request handling and application endpoints
- `app/models/` — SQLAlchemy database models
- `app/services/` — Scoring, ranking, progression, streak, and badge logic
- `app/templates/` — Jinja2 HTML templates
- `app/static/` — CSS and JavaScript assets
- `migrations/` — Database schema migrations
- `tests/` — Automated tests
- `docs/` — Project documentation

The application uses SQLite for persistence and Flask-Migrate for schema management.

Additional architectural details are documented in `docs/architecture.md`.

---

## Documentation

Additional project documentation is available in the `docs/` directory.

| File | Description |
|------|-------------|
| `architecture.md` | Application architecture and database design |
| `requirements.md` | Functional and non-functional requirements |
| `scope-changes.md` | Implementation decisions and scope changes |
| `testing-report.md` | Testing results and verification evidence |
| `github-issues.md` | Development issues and planning |

---

## Scope Changes

The following decisions were made during implementation:

### Email Verification

Email verification was deferred.

Users can register and log in using validated credentials and securely hashed passwords.

### Group Leaderboards

Private group leaderboards display lifetime XP.

Daily and weekly leaderboard views were excluded from the final implementation scope.

### Task Completion

One-time tasks can be completed regardless of whether they have a deadline.

Tasks cannot award XP for completion dates before their creation date.

### Long-Term Goals

Long-term goals organize short-term tasks and do not award additional XP when completed.

See `docs/scope-changes.md` for further details.

---

## Project Contributors

**Anthony Ghaith**
- Frontend development and interface design
- Task management implementation
- Recurring tasks and long-term goals
- Groups and leaderboard functionality
- Streaks and achievements
- Automated testing and CI verification
- Documentation and integration testing

**Abhinav Suresh**
- Flask application foundation and database architecture
- Authentication security and CSRF integration
- Task management integration and XP integrity
- Ranking and progression implementation
- Group invitation integration
- Automated testing and CI verification
- Documentation and integration testing

Both contributors participated in development, testing, and integration throughout the project.