from datetime import date, datetime, time, timezone

from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Task, TaskCompletion
from app.services.scoring import calculate_task_points

bp = Blueprint("tasks", __name__)


@bp.post("/create_task")
@login_required
def create_task():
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
    deadline_value = request.form.get("deadline", "").strip()

    try:
        deadline = parse_deadline(deadline_value)
    except ValueError:
        return render_template(
            "task_creation.html",
            error="Enter a valid deadline date.",
        ), 400

    task = Task(
        user_id=current_user.id,
        title=title,
        description=description,
        priority=priority,
        difficulty=difficulty,
        deadline=deadline,
    )
    db.session.add(task)
    db.session.commit()
    return redirect(url_for("pages.tasks"))


def parse_deadline(value):
    """Convert an optional YYYY-MM-DD deadline into a UTC datetime."""

    if not value:
        return None

    try:
        selected_date = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Enter a valid deadline date.") from error

    return datetime.combine(
        selected_date,
        time.max,
        tzinfo=timezone.utc,
    )


@bp.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    task = db.first_or_404(
        db.select(Task).where(
            Task.id == task_id,
            Task.user_id == current_user.id,
        )
    )
    if task.status == "completed":
        return "Completed tasks cannot be edited.", 409

    if request.method == "GET":
        return render_template("task_edit.html", task=task)

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "")
    difficulty = request.form.get("difficulty", "")

    levels = {"low", "medium", "high"}

    if not title or len(title) > 160 or not description:
        return render_template(
            "task_edit.html",
            task=task,
            error="Enter a valid title and description.",
        ), 400

    if priority not in levels or difficulty not in levels:
        return render_template(
            "task_edit.html",
            task=task,
            error="Choose a valid priority and difficulty.",
        ), 400
    deadline_value = request.form.get("deadline", "").strip()

    try:
        deadline = parse_deadline(deadline_value)
    except ValueError:
        return render_template(
            "task_edit.html",
            task=task,
            error="Enter a valid deadline date.",
        ), 400
    task.title = title
    task.description = description
    task.priority = priority
    task.difficulty = difficulty
    task.deadline = deadline

    db.session.commit()

    return redirect(url_for("pages.tasks"))


@bp.post("/tasks/<int:task_id>/delete")
@login_required
def delete_task(task_id):
    task = db.first_or_404(
        db.select(Task).where(
            Task.id == task_id,
            Task.user_id == current_user.id,
        )
    )

    if task.status != "pending":
        return "Completed tasks cannot be deleted.", 409

    db.session.delete(task)
    db.session.commit()

    return redirect(url_for("pages.tasks"))


@bp.post("/tasks/<int:task_id>/complete")
@login_required
def complete_task(task_id):
    task = db.first_or_404(
        db.select(Task).where(
            Task.id == task_id,
            Task.user_id == current_user.id,
        )
    )

    if task.status == "completed":
        return "This task has already been completed.", 409

    points = calculate_task_points(
        task.difficulty,
        task.priority,
    )

    task.status = "completed"

    completion = TaskCompletion(
        task_id=task.id,
        user_id=current_user.id,
        points_awarded=points,
    )

    db.session.add(completion)
    db.session.commit()

    return redirect(url_for("pages.tasks"))
