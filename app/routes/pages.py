from datetime import date

from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Task, TaskCompletion
from app.scheduling import is_recurring_today

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    lifetime_xp = db.session.scalar(
        db.select(db.func.coalesce(db.func.sum(TaskCompletion.points_awarded), 0)).where(
            TaskCompletion.user_id == current_user.id
        )
    )
    local_date = request.args.get("date")
    if local_date is None:
        return render_template(
            "dashboard.html", user=current_user, today=None, lifetime_xp=lifetime_xp
        )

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
    completed_ids = set(
        db.session.execute(
            db.select(TaskCompletion.task_id).where(
                TaskCompletion.user_id == current_user.id, TaskCompletion.occurrence_date == today
            )
        ).scalars()
    )
    recurring = [
        task for task in tasks if task.id not in completed_ids and is_recurring_today(task, today)
    ]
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
        lifetime_xp=lifetime_xp,
    )


@bp.get("/tasks")
@login_required
def tasks():
    user_tasks = (
        db.session.execute(
            db.select(Task)
            .where(Task.user_id == current_user.id, Task.status == "pending")
            .order_by(Task.created_at.desc(), Task.id.desc())
        )
        .scalars()
        .all()
    )
    return render_template("tasks.html", user=current_user, tasks=user_tasks)


@bp.get("/task_archive")
@login_required
def task_archive():
    completed_at = (
        db.select(db.func.max(TaskCompletion.completed_at))
        .where(
            TaskCompletion.task_id == Task.id,
            TaskCompletion.user_id == current_user.id,
            TaskCompletion.occurrence_date.is_(None),
        )
        .scalar_subquery()
    )
    completed_tasks = db.session.execute(
        db.select(Task, completed_at.label("completed_at"))
        .where(
            Task.user_id == current_user.id,
            Task.status == "completed",
            Task.recurrence == "none",
        )
        .order_by(completed_at.desc(), Task.id.desc())
    ).all()
    return render_template("task_archive.html", tasks=completed_tasks)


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
