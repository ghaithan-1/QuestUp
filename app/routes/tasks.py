from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Task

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
