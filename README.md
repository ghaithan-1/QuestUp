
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

The project foundation is implemented.

Completed:
- Flask application architecture
- SQLite database models and migrations
- Basic frontend templates and styling
- Health-check endpoint
- Foundation automated tests
- Static-analysis configuration
- Docker application container
- GitHub Actions CI configuration

In progress:
- User registration and login
- Task management
- Scoring and ranking
- Recurring tasks and long-term goals
- Streaks and achievements
- Private groups and invitations
- Leaderboards and dashboard statistics

The current frontend includes placeholders for functionality that has not yet been implemented.
Tasks can save an optional due date or a recurrence (daily, weekly, monthly, or
selected weekdays). Recurring tasks reuse the same task and record each completion.
The dashboard uses the browser's local date to show incomplete one-time tasks due
today and recurring tasks scheduled for today. Weekly and monthly tasks require a
first occurrence; a monthly task due on a day missing from a month appears on that
month's last day. Existing weekly and monthly tasks without a first occurrence
must be edited to choose one.
Completing a recurring task hides it until its next scheduled day; completing a
one-time task marks it complete permanently. Each completion awards XP based on
difficulty: 10 for easy, 20 for medium, and 30 for hard.
The task manager lists active tasks; the task archive lists completed one-time
tasks and long-term tasks. Long-term tasks organize short-term tasks, cannot be
nested or recurring, and can have an optional due date. Add or assign short-term
tasks using the task form. A long-term task appears on the dashboard with its active
subtasks until the goal is completed;
it can be completed manually after at least one one-time subtask is complete and
all one-time subtasks are complete. Recurring subtasks do not block completion and
are stopped when the long-term task is completed. Long-term tasks award no extra XP.
Tasks can be deleted from the modify page after confirmation. Deleting a long-term
task also deletes its subtasks. Deleted tasks disappear from the task manager,
dashboard, and archive, but their completion records and earned XP are retained.
Daily streaks increase once per day when any task is completed. A scheduled day
without a completion resets the streak at midnight; a day with no scheduled tasks
is a break day. Deleting or rescheduling the last task makes an unfinished day a
break day, while completed days keep their credit. Tracking starts when the browser
timezone is first detected; past streaks are not reconstructed. The saved timezone
remains fixed if the user later travels. JavaScript is required for initial setup.
The progress page shows permanent badges for streaks of 3, 5, 10, 25, and 100 days.
Existing stored streak counts receive applicable badges when the migration is applied;
older streaks that have already reset cannot be reconstructed.
Signed-in users can create private groups by name. The owner is added as a member
and can view the group's invite code. Members can leave groups; owners cannot leave
their own groups. Group pages show members ranked by lifetime XP, including XP earned
before joining the group.

## Local Development Setup

Requirements:
- Python 3.11 or later
- Git

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Create environment configuration:

```bash
cp .env.example .env
```

Generate a secret key using:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Replace the placeholder SECRET_KEY value in `.env` with your generated secret.

Initialize the database:

```bash
flask --app run.py db upgrade
```

Run this command again after pulling new migrations to update an existing database.

Run the application:

```bash
flask --app run.py run --debug
```

Open:

http://127.0.0.1:5000

## Docker Setup

Requirements:
- Docker Desktop
- Docker Compose

Create `.env` as described in the local setup instructions.

Build the container:

```bash
docker compose build
```

Start QuestUp:

```bash
docker compose up -d
```

Apply database migrations:

```bash
docker compose exec questup flask --app run.py db upgrade
```

Open:

http://127.0.0.1:8080

Stop the container:

```bash
docker compose down
```

## Automated Testing

Run:

```bash
python -m pytest -v
```

Generate coverage results:

```bash
python -m pytest --cov=app --cov-report=term-missing --cov-report=xml
```

## Static Analysis

Run:

```bash
ruff check .
ruff format --check .
bandit -r app -ll
```

## Continuous Integration

GitHub Actions runs automated tests and static-analysis checks on pull requests and pushes to the main branch.

See `.github/workflows/ci.yml`.

## Documentation

Additional project documentation is available in the `docs/` directory.

## Scope Changes

Real email verification has been deferred for the initial implementation.

The application will still support secure account registration and login.