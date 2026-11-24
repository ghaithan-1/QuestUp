from calendar import monthrange
from datetime import date

from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Task
from app.routes.tasks import WEEKDAYS

bp = Blueprint("pages", __name__)


def is_recurring_today(task, today):
    if task.recurrence == "daily":
        return True
    if task.recurrence == "weekly" and task.recurrence_days:
        return WEEKDAYS[today.weekday()] in task.recurrence_days.split(",")
    if task.recurrence_start is None or today < task.recurrence_start:
        return False
    if task.recurrence == "weekly":
        return today.weekday() == task.recurrence_start.weekday()
    if task.recurrence == "monthly":
        last_day = monthrange(today.year, today.month)[1]
        return today.day == min(task.recurrence_start.day, last_day)
    return False


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    local_date = request.args.get("date")
    if local_date is None:
        return render_template("dashboard.html", user=current_user, today=None)

    try:
        today = date.fromisoformat(local_date)
        if today.isoformat() != local_date:
            raise ValueError
    except ValueError:
        abort(400, description="Invalid local date.")

    tasks = (
        db.session.execute(
            db.select(Task)
            .where(Task.user_id == current_user.id, Task.status == "pending")
            .order_by(Task.created_at.desc(), Task.id.desc())
        )
        .scalars()
        .all()
    )
    one_time = [
        task
        for task in tasks
        if task.recurrence == "none" and task.deadline and task.deadline.date() == today
    ]
    recurring = [task for task in tasks if is_recurring_today(task, today)]
    missing_start = [
        task
        for task in tasks
        if task.recurrence in {"weekly", "monthly"}
        and not task.recurrence_days
        and task.recurrence_start is None
    ]
    return render_template(
        "dashboard.html",
        user=current_user,
        today=today,
        one_time=one_time,
        recurring=recurring,
        missing_start=missing_start,
    )


@bp.get("/tasks")
@login_required
def tasks():
    user_tasks = (
        db.session.execute(
            db.select(Task)
            .where(Task.user_id == current_user.id)
            .order_by(Task.created_at.desc(), Task.id.desc())
        )
        .scalars()
        .all()
    )
    return render_template("tasks.html", user=current_user, tasks=user_tasks)


@bp.get("/progress")
@login_required
def progress():
    return render_template("progress.html", user=current_user)


@bp.get("/groups")
@login_required
def groups():
    return render_template("groups.html", user=current_user)


@bp.get("/task_creation")
@login_required
def task_creation():
    return render_template("task_creation.html", user=current_user)
