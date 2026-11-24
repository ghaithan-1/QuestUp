from datetime import date, datetime, time

from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Task

bp = Blueprint("tasks", __name__)

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def parse_date(value, error):
    try:
        parsed_date = date.fromisoformat(value)
        if parsed_date.isoformat() != value:
            raise ValueError
    except ValueError:
        raise ValueError(error) from None
    return parsed_date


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
