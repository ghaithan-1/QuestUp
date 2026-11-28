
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