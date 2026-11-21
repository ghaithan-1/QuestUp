# QuestUp — Phase I/II scope baseline

Project members: Anthony Ghaith and Abhinav Suresh.

Phase II use cases: UC01 create account; UC02 login; UC03 create task; UC04 edit task;
UC05 complete task; UC06 view progress; UC07 create group; UC08 join group;
UC09 view private group leaderboard.

Phase I additional features: task deadlines, short/long-term classification, subtasks,
daily/weekly/monthly recurrence, weighted scoring, ranks, streaks, badges, dashboard,
private groups and invite codes, and daily/weekly/lifetime leaderboard windows.

Non-functional requirements: secure password handling, representative user-action responses
within 2 seconds, at least 20 group members, and statistics updated after user actions.

## Proposed rules (approve before implementation)

- Difficulty base points: low 10, medium 20, high 30 (from Phase I).
- Priority bonus: low 0, medium 5, high 10 (proposed).
- Rank minimums: Beginner 0, Apprentice 100, Adventurer 300, Achiever 600,
  Expert 1000, Master 1750, Legend 3000 (proposed).
- Parent goals award no additional points; subtasks award points once (proposed).
- A daily streak qualifies when all tasks scheduled for that date are completed,
  with at least one task scheduled that day (proposed; timezone and overdue policy TBD).
- Daily and weekly totals use the completion timestamp, not task creation date.
- An individual task is completed only once; recurrence creates a new occurrence.
- A member may join a private group via code or an in-app invitation.
- Email verification is deferred by explicit project decision (scope change).

Foundation pages are previews only: real user interactions are planned for Days 2–5.
