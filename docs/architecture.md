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
- A long-term Task may contain short-term Tasks belonging to the same user; long-term
  Tasks cannot have a parent. Their type cannot be changed after creation.
- TaskCompletion records an immutable awarded-point snapshot per completion; recurring
  tasks use the local occurrence date to distinguish completions.
- Tasks are soft-deleted to preserve completion records and lifetime XP. Deleting a
  long-term task also soft-deletes its subtasks; deleted tasks are excluded from views
  and task actions.
- User streak state stores the browser timezone detected when tracking starts, the
  current local day, its completion flag, and the streak count. Before task mutations
  or dashboard display, elapsed days are reconciled against the prior schedule.
  Completed days keep their credit even if their tasks are subsequently deleted.
  The initially detected timezone remains fixed if the user later travels.
- Group has a creator, many GroupMember records, and GroupInvitation records.
- Badge achievements attach through UserBadge. Reaching a streak milestone awards
  its badge in the completion transaction; resetting a streak never removes an award.
  The streak badge migration backfills milestones from each user's stored streak count.

## Security and correctness decisions

- Never store plaintext passwords; Werkzeug hashes passwords.
- The development-only secret is not suitable for deployment; use `.env`.
- Access-control checks must be implemented when routes become functional.
- Completing a one-time task atomically creates a completion and updates task state;
  recurring tasks remain pending and record one completion per scheduled date.
- A long-term task awards no XP and may be completed once at least one one-time
  subtask exists and all one-time subtasks are complete. Completing it stops its
  recurring subtasks without awarding XP for stopping them.
- Unique constraints prevent duplicate recurring occurrences and duplicate group membership.
- Group leaderboards show members' lifetime completion points, including points
  earned before joining, and never expose private task details.
