"""Maintain streaks using the user's saved local calendar."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.extensions import db
from app.models import Task, User
from app.scheduling import is_recurring_today
from app.services.badges import award_streak_badges


def local_today(user):
    return datetime.now(timezone.utc).astimezone(ZoneInfo(user.streak_timezone)).date()


def pending_tasks(user):
    return (
        db.session.execute(
            db.select(Task).where(
                Task.user_id == user.id,
                Task.status == "pending",
                Task.is_deleted.is_(False),
            )
        )
        .scalars()
        .all()
    )


def has_scheduled_task(tasks, day):
    return any(
        (task.recurrence == "none" and task.deadline and task.deadline.date() == day)
        or (task.recurrence != "none" and is_recurring_today(task, day))
        for task in tasks
    )


def streak_status(user):
    if user.streak_completed_today:
        return "Safe today"
    if has_scheduled_task(pending_tasks(user), user.streak_date):
        return "Complete a task by midnight"
    return "Break day"


def lock_and_advance(user):
    # The update serializes streak changes on SQLite as well as databases with row locks.
    db.session.execute(
        db.update(User).where(User.id == user.id).values(streak_count=User.streak_count)
    )
    db.session.refresh(user)
    if user.streak_timezone is None:
        return

    today = local_today(user)
    if user.streak_date is None:
        user.streak_date = today
        return
    if today <= user.streak_date:
        return

    pending = pending_tasks(user)
    day = user.streak_date
    completed = user.streak_completed_today
    while day < today:
        if not completed and has_scheduled_task(pending, day):
            user.streak_count = 0
            break
        day += timedelta(days=1)
        completed = False

    user.streak_date = today
    user.streak_completed_today = False


def record_completion(user, completion_date=None):
    if user.streak_timezone is None:
        return

    if completion_date is not None and completion_date != local_today(user):
        return

    if user.streak_completed_today:
        return

    user.streak_count += 1
    user.streak_completed_today = True

    award_streak_badges(user)
