# Scope Decisions and Changes

## Email Verification

Email verification was deferred from the Phase III implementation.

Users can register and authenticate using validated credentials.
Passwords are securely hashed, and authentication forms use CSRF protection.

## Group Leaderboards

The final implementation supports lifetime XP leaderboards for private groups.

Daily and weekly group leaderboard views are excluded from the final scope.

Lifetime rankings include all XP earned by group members, including XP
earned before joining the group.

## Task Completion

Active one-time tasks can be completed once regardless of whether they
have a deadline.

Deadlines indicate when work is due but do not restrict completion.

Recurring tasks can only award XP for eligible scheduled dates occurring
on or after the task's creation date.

Duplicate completion awards are prevented.

## Scoring

Difficulty base points:
- Low: 10 XP
- Medium: 20 XP
- High: 30 XP

Priority bonuses:
- Low: 0 XP
- Medium: 5 XP
- High: 10 XP

Long-term goals do not award additional XP.

## Final Implementation Scope

The final application includes:

- Account registration and authentication
- Task management and recurring tasks
- Long-term goals and subtasks
- XP scoring and ranking progression
- Daily streaks and milestone badges
- Private groups and invitations
- Lifetime group leaderboards
- Dashboard and progress statistics