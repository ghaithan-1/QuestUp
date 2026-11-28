# QuestUp — Phase I/II scope baseline

Project members: Anthony Ghaith and Abhinav Suresh.

Phase II use cases: UC01 create account; UC02 login; UC03 create task; UC04 edit task;
UC05 complete task; UC06 view progress; UC07 create group; UC08 join group;
UC09 view private group leaderboard.

Phase I additional features: task deadlines, short/long-term classification, subtasks,
daily/weekly/monthly recurrence, weighted scoring, ranks, streaks, badges, dashboard,
private groups and invite codes, and lifetime leaderboard window.

Non-functional requirements: secure password handling, representative user-action responses
within 2 seconds, at least 20 group members, and statistics updated after user actions.

## Confirmed Implementation Rules
- Difficulty base points: low 10, medium 20, high 30 (from Phase I).
- Priority bonus: low 0, medium 5, high 10 (proposed).
- Rank minimums: Beginner 0, Apprentice 100, Achiever 600,
  Expert 1000, Master 1750, Legend 3000
- Long-term tasks award no additional points; short-term tasks award points on completion.
- A daily streak increases once on a day when at least one task is completed. A day
  with scheduled tasks and no completion breaks the streak at local midnight;
  a day with no scheduled tasks is a break day. Deleting or rescheduling the
  last scheduled task makes an unfinished day a break day; completed days retain credit.
  Streaks start when the browser timezone is first saved, without reconstructing history.
- Permanent streak badges are awarded at 3, 5, 10, 25, and 100 streak days.
  Existing stored streaks receive any corresponding badges when the migration runs;
  previously lost streaks cannot be reconstructed.
- Daily and weekly totals use the completion timestamp, not task creation date.
- A one-time task is completed only once; recurring tasks have one completion per scheduled date.
- A member may join a private group via code or an in-app invitation.
- Email verification is deferred by explicit project decision (scope change).
- Active one-time tasks can be completed once regardless of their deadline.
- Task completions cannot award XP for dates before task creation.
- Group leaderboards use lifetime XP only.