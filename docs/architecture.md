# QuestUp architecture

One Flask application renders Jinja2 HTML templates and serves static CSS.
Flask route blueprints handle HTTP requests; application services (added on upcoming days)
implement scoring, recurrence, groups, rankings, and streaks; SQLAlchemy models persist
entities to SQLite. Migrations track schema evolution. `create_app` makes isolated
test instances possible. `tests/` uses a temporary SQLite database per test fixture.
Signed-in users can create tasks with a title, description, priority, and difficulty;
the tasks page lists only tasks owned by the current user.

## Data model

- User owns zero or more Tasks.
- Task may have a parent Task for a long-term goal.
- TaskCompletion records an immutable awarded-point snapshot per completion; recurring
  tasks use the local occurrence date to distinguish completions.
- Group has a creator, many GroupMember records, and GroupInvitation records.
- Badge achievements attach through UserBadge.

## Security and correctness decisions

- Never store plaintext passwords; Werkzeug hashes passwords.
- The development-only secret is not suitable for deployment; use `.env`.
- Access-control checks must be implemented when routes become functional.
- Completing a one-time task atomically creates a completion and updates task state;
  recurring tasks remain pending and record one completion per scheduled date.
- Unique constraints prevent duplicate recurring occurrences and duplicate group membership.
- Group leaderboards must aggregate points and never expose private task details.
