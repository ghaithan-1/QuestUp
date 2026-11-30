from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased

from app.extensions import db
from app.models import Task, TaskCompletion
from app.scheduling import WEEKDAYS, is_recurring_today, parse_date
from app.services import streaks
from app.services.scoring import calculate_task_points
from app.services.streaks import lock_and_advance, record_completion

bp = Blueprint("tasks", __name__)


def available_goals(task=None):
    status_filter = Task.status == "pending"
    if task is not None and task.parent_task_id:
        status_filter = or_(status_filter, Task.id == task.parent_task_id)
    return (
        db.session.execute(
            db.select(Task)
            .where(
                Task.user_id == current_user.id,
                Task.task_type == "long",
                Task.is_deleted.is_(False),
                status_filter,
            )
            .order_by(Task.title, Task.id)
        )
        .scalars()
        .all()
    )


def render_task_form(template, error, task=None):
    context = {"error": error, "goals": available_goals(task)}
    if task is not None:
        context["task"] = task
    return render_template(template, **context), 400


def read_hierarchy(form, task=None):
    task_type = task.task_type if task else form.get("task_type", "short")
    if task_type not in {"short", "long"}:
        raise ValueError("Choose a valid task type.")
    if task and form.get("task_type", task_type) != task_type:
        raise ValueError("A task's type cannot be changed after creation.")
    parent_value = form.get("parent_task_id", "")
    if not parent_value:
        return task_type, None
    if task_type == "long":
        raise ValueError("A long-term task cannot belong to another task.")
    try:
        parent_id = int(parent_value)
    except ValueError:
        raise ValueError("Choose a valid long-term task.") from None
    if not 0 < parent_id <= 9223372036854775807:
        raise ValueError("Choose a valid long-term task.")
    parent = db.session.execute(
        db.select(Task)
        .where(
            Task.id == parent_id,
            Task.user_id == current_user.id,
            Task.task_type == "long",
            Task.is_deleted.is_(False),
        )
        .with_for_update()
    ).scalar_one_or_none()
    if parent is None or (
        parent.status != "pending" and (task is None or task.parent_task_id != parent_id)
    ):
        raise ValueError("Choose an active long-term task that belongs to you.")
    return task_type, parent_id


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
    lock_and_advance(current_user._get_current_object())
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "")
    difficulty = request.form.get("difficulty", "")
    levels = {"low", "medium", "high"}

    if not title or len(title) > 160 or not description:
        return render_task_form(
            "task_creation.html", "Enter a title of up to 160 characters and a description."
        )
    if priority not in levels or difficulty not in levels:
        return render_task_form("task_creation.html", "Choose a valid priority and difficulty.")

    try:
        task_type, parent_id = read_hierarchy(request.form)
        deadline, recurrence, recurrence_days, recurrence_start = read_schedule(request.form)
        if task_type == "long" and recurrence != "none":
            raise ValueError("Long-term tasks cannot recur.")
    except ValueError as error:
        return render_task_form("task_creation.html", str(error))

    task = Task(
        user_id=current_user.id,
        task_type=task_type,
        parent_task_id=parent_id,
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
    lock_and_advance(current_user._get_current_object())
    task = Task.query.filter_by(
        id=task_id, user_id=current_user.id, is_deleted=False
    ).first_or_404()
    if task.task_type != "short":
        abort(400, description="Complete long-term tasks through their goal action.")

    try:
        today = parse_date(request.form.get("date", ""), "Invalid local date.")
    except ValueError as error:
        abort(400, description=str(error))

    user = current_user._get_current_object()

    if user.streak_timezone is not None:
        current_day = streaks.local_today(user)
    else:
        current_day = datetime.now(timezone.utc).date()

    if today > current_day:
        abort(400, description="Tasks cannot be completed for future dates.")
    created_at = task.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    if user.streak_timezone:
        task_creation_date = created_at.astimezone(ZoneInfo(user.streak_timezone)).date()
    else:
        task_creation_date = created_at.astimezone(timezone.utc).date()

    if today < task_creation_date:
        abort(400, description="Tasks cannot be completed before their creation date.")

    return_to = request.form.get("return_to")
    from_task_list = return_to in {"tasks", "dashboard"}

    if from_task_list and task.recurrence != "none":
        abort(400, description="Recurring tasks must be completed from the dashboard.")
    destination = (
        url_for("pages.tasks")
        if return_to == "tasks"
        else url_for("pages.dashboard", date=today.isoformat())
    )
    if task.status != "pending":
        return redirect(destination, code=303)

    recurring = task.recurrence != "none"
    if recurring:
        if not is_recurring_today(task, today):
            abort(400, description="This recurring task is not scheduled for that date.")
    elif not from_task_list and (task.deadline is None or task.deadline.date() != today):
        abort(400, description="This task is not due on that date.")

    # Lock the pending task so stopping a recurring subtask cannot race its completion.
    result = db.session.execute(
        db.update(Task)
        .where(
            Task.id == task.id,
            Task.user_id == current_user.id,
            Task.status == "pending",
            Task.is_deleted.is_(False),
        )
        .values(status="pending" if recurring else "completed")
    )
    if result.rowcount == 0:
        db.session.rollback()
        return redirect(destination, code=303)

    db.session.add(
        TaskCompletion(
            task_id=task.id,
            user_id=current_user.id,
            occurrence_date=today if recurring else None,
            points_awarded=calculate_task_points(
                task.difficulty,
                task.priority,
            ),
        )
    )
    record_completion(current_user, completion_date=today)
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
        return redirect(destination, code=303)
    flash("Quest completed.")
    return redirect(destination, code=303)


@bp.post("/complete_goal/<int:task_id>")
@login_required
def complete_goal(task_id):
    lock_and_advance(current_user._get_current_object())
    goal = db.session.execute(
        db.select(Task)
        .where(
            Task.id == task_id,
            Task.user_id == current_user.id,
            Task.task_type == "long",
            Task.is_deleted.is_(False),
        )
        .with_for_update()
    ).scalar_one_or_none()
    if goal is None:
        abort(404)
    destination = url_for("pages.tasks")
    if request.form.get("return_to") == "dashboard":
        local_date = request.form.get("date", "")
        if local_date:
            try:
                today = parse_date(local_date, "Invalid local date.")
            except ValueError as error:
                abort(400, description=str(error))
            destination = url_for("pages.dashboard", date=today.isoformat())
        else:
            destination = url_for("pages.dashboard")
    if goal.status != "pending":
        return redirect(destination, code=303)

    child = aliased(Task)
    one_time = db.select(child.id).where(
        child.parent_task_id == task_id,
        child.user_id == current_user.id,
        child.task_type == "short",
        child.recurrence == "none",
        child.is_deleted.is_(False),
    )
    pending = one_time.where(child.status != "completed")
    result = db.session.execute(
        db.update(Task)
        .where(
            Task.id == task_id,
            Task.user_id == current_user.id,
            Task.task_type == "long",
            Task.status == "pending",
            Task.is_deleted.is_(False),
            one_time.exists(),
            ~pending.exists(),
        )
        .values(status="completed")
    )
    if result.rowcount == 0:
        db.session.rollback()
        flash("Complete at least one one-time subtask and finish all one-time subtasks first.")
        return redirect(destination, code=303)
    db.session.execute(
        db.update(Task)
        .where(
            Task.parent_task_id == task_id,
            Task.user_id == current_user.id,
            Task.task_type == "short",
            Task.recurrence != "none",
            Task.status == "pending",
            Task.is_deleted.is_(False),
        )
        .values(status="completed")
    )
    db.session.add(TaskCompletion(task_id=task_id, user_id=current_user.id, points_awarded=0))
    record_completion(current_user)
    db.session.commit()
    flash("Long-term quest completed.")
    return redirect(destination, code=303)


@bp.route("/modify_task", methods=["GET", "POST"])
@login_required
def modify_task():
    if request.method == "POST":
        lock_and_advance(current_user._get_current_object())
    task_id = (request.args if request.method == "GET" else request.form).get("task_id", type=int)
    if task_id is None:
        abort(404)
    task = Task.query.filter_by(
        id=task_id, user_id=current_user.id, is_deleted=False
    ).first_or_404()
    if task.status == "completed":
        return "Completed tasks cannot be edited.", 409
    if request.method == "GET":
        return render_template("task_modification.html", task=task, goals=available_goals(task))

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "")
    difficulty = request.form.get("difficulty", "")
    levels = {"low", "medium", "high"}

    if not title or len(title) > 160 or not description:
        return render_task_form(
            "task_modification.html",
            "Enter a title of up to 160 characters and a description.",
            task,
        )
    if priority not in levels or difficulty not in levels:
        return render_task_form(
            "task_modification.html", "Choose a valid priority and difficulty.", task
        )

    try:
        task_type, parent_id = read_hierarchy(request.form, task)
        deadline, recurrence, recurrence_days, recurrence_start = read_schedule(request.form)
        if task_type == "long" and recurrence != "none":
            raise ValueError("Long-term tasks cannot recur.")
    except ValueError as error:
        return render_task_form("task_modification.html", str(error), task)

    task.title = title
    task.description = description
    task.priority = priority
    task.difficulty = difficulty
    task.parent_task_id = parent_id
    task.deadline = deadline
    task.recurrence = recurrence
    task.recurrence_days = recurrence_days
    task.recurrence_start = recurrence_start
    db.session.commit()
    return redirect(url_for("pages.tasks"))


@bp.get("/confirm_delete_task/<int:task_id>")
@login_required
def confirm_delete_task(task_id):
    task = Task.query.filter_by(
        id=task_id, user_id=current_user.id, is_deleted=False
    ).first_or_404()
    return render_template("task_delete_confirmation.html", task=task)


@bp.post("/delete_task/<int:task_id>")
@login_required
def delete_task(task_id):
    lock_and_advance(current_user._get_current_object())
    task = db.session.execute(
        db.select(Task)
        .where(Task.id == task_id, Task.user_id == current_user.id, Task.is_deleted.is_(False))
        .with_for_update()
    ).scalar_one_or_none()
    if task is None:
        abort(404)
    if task.task_type == "long":
        db.session.execute(
            db.update(Task)
            .where(Task.parent_task_id == task.id, Task.user_id == current_user.id)
            .values(is_deleted=True)
        )
    task.is_deleted = True
    db.session.commit()
    flash("Quest deleted. Previously earned XP was kept.")
    return redirect(url_for("pages.tasks"), code=303)
