from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Task

bp = Blueprint("tasks", __name__)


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

    task = Task(
        user_id=current_user.id,
        title=title,
        description=description,
        priority=priority,
        difficulty=difficulty,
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

    task.title = title
    task.description = description
    task.priority = priority
    task.difficulty = difficulty
    db.session.commit()
    return redirect(url_for("pages.tasks"))
