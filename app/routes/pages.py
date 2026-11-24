from flask import Blueprint, render_template
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Task

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", user=current_user)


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
