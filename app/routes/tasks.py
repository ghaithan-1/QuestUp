from datetime import datetime, time

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Task, TaskCompletion
from app.scheduling import WEEKDAYS, is_recurring_today, parse_date

bp = Blueprint("tasks", __name__)


def read_schedule(form):
    due_date = form.get("due_date", "")
    recurring = form.get("is_recurring") == "on"
    recurrence = form.get("recurrence", "")
    days = form.getlist("recurrence_days")
    start = form.get("recurrence_start", "")

    if recurring:
        if due_date:
            raise ValueError("A recurring task cannot also have a due date.")
        if recurrence not in {"daily", "weekly", "monthly", "weekdays"}:
            raise ValueError("Choose a valid recurrence.")
        if recurrence == "weekdays":
            if start:
                raise ValueError("A start date is only used for weekly or monthly recurrence.")
            if not days or any(day not in WEEKDAYS for day in days):
                raise ValueError("Choose at least one valid day of the week.")
            selected_days = ",".join(day for day in WEEKDAYS if day in days)
            return None, "weekly", selected_days, None
        if days:
            raise ValueError("Days of the week can only be used with selected weekdays.")
        if recurrence in {"weekly", "monthly"}:
            start_date = parse_date(start, "Choose a valid start date for this recurrence.")
        elif start:
            raise ValueError("A start date is only used for weekly or monthly recurrence.")
        else:
            start_date = None
        return None, recurrence, None, start_date

    if recurrence or days or start:
        raise ValueError("Choose recurring before selecting a recurrence.")
    if not due_date:
        return None, "none", None, None
    parsed_date = parse_date(due_date, "Enter a valid due date.")
    return datetime.combine(parsed_date, time.min), "none", None, None


@bp.post("/create_task")
@login_required
def create_task():
    task_id = request.form.get("task_id")
    if task_id:
        return redirect(url_for("tasks.modify_task", task_id=task_id))
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "")
    difficulty = request.form.get("difficulty", "")
    levels = {"low", "medium", "high"}

    if not title or len(title) > 160 or not description:
        return render_template(
            "task_creation.html", error="Enter a title of up to 160 characters and a description."
        ), 400
    if priority not in levels or difficulty not in levels:
        return render_template(
            "task_creation.html", error="Choose a valid priority and difficulty."
        ), 400

    try:
        deadline, recurrence, recurrence_days, recurrence_start = read_schedule(request.form)
    except ValueError as error:
        return render_template("task_creation.html", error=str(error)), 400

    task = Task(
        user_id=current_user.id,
        title=title,
        description=description,
        priority=priority,
        difficulty=difficulty,
        deadline=deadline,
        recurrence=recurrence,
        recurrence_days=recurrence_days,
        recurrence_start=recurrence_start,
    )
    db.session.add(task)
    db.session.commit()
    return redirect(url_for("pages.tasks"))


@bp.post("/complete_task/<int:task_id>")
@login_required
def complete_task(task_id):
    task = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    try:
        today = parse_date(request.form.get("date", ""), "Invalid local date.")
    except ValueError as error:
        abort(400, description=str(error))

    dashboard = url_for("pages.dashboard", date=today.isoformat())
    if task.status != "pending":
        return redirect(dashboard, code=303)

    recurring = task.recurrence != "none"
    if recurring:
        if not is_recurring_today(task, today):
            abort(400, description="This recurring task is not scheduled for that date.")
    elif task.deadline is None or task.deadline.date() != today:
        abort(400, description="This task is not due on that date.")

    if not recurring:
        result = db.session.execute(
            db.update(Task)
            .where(Task.id == task.id, Task.user_id == current_user.id, Task.status == "pending")
            .values(status="completed")
        )
        if result.rowcount == 0:
            db.session.rollback()
            return redirect(dashboard, code=303)

    scores = {"low": 10, "medium": 20, "high": 30}
    db.session.add(
        TaskCompletion(
            task_id=task.id,
            user_id=current_user.id,
            occurrence_date=today if recurring else None,
            points_awarded=scores[task.difficulty],
        )
    )
    try:
        db.session.commit()
    except IntegrityError as error:
        db.session.rollback()
        sqlite_duplicate = (
            getattr(error.orig, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE"
            and str(error.orig)
            == "UNIQUE constraint failed: task_completions.task_id, task_completions.occurrence_date"
        )
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if (
            not recurring
            or not (sqlite_duplicate or constraint == "uq_task_completion_occurrence")
            or not db.session.execute(
                db.select(TaskCompletion.id).where(
                    TaskCompletion.task_id == task_id,
                    TaskCompletion.user_id == current_user.id,
                    TaskCompletion.occurrence_date == today,
                )
            ).first()
        ):
            raise
        return redirect(dashboard, code=303)
    flash("Quest completed.")
    return redirect(dashboard, code=303)


@bp.route("/modify_task", methods=["GET", "POST"])
@login_required
def modify_task():
    task_id = (request.args if request.method == "GET" else request.form).get("task_id", type=int)
    if task_id is None:
        abort(404)
    task = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()

    if request.method == "GET":
        return render_template("task_modification.html", task=task)

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "")
    difficulty = request.form.get("difficulty", "")
    levels = {"low", "medium", "high"}

    if not title or len(title) > 160 or not description:
        return render_template(
            "task_modification.html",
            task=task,
            error="Enter a title of up to 160 characters and a description.",
        ), 400
    if priority not in levels or difficulty not in levels:
        return render_template(
            "task_modification.html", task=task, error="Choose a valid priority and difficulty."
        ), 400

    try:
        deadline, recurrence, recurrence_days, recurrence_start = read_schedule(request.form)
    except ValueError as error:
        return render_template("task_modification.html", task=task, error=str(error)), 400

    task.title = title
    task.description = description
    task.priority = priority
    task.difficulty = difficulty
    task.deadline = deadline
    task.recurrence = recurrence
    task.recurrence_days = recurrence_days
    task.recurrence_start = recurrence_start
    db.session.commit()
    return redirect(url_for("pages.tasks"))
