from flask import Blueprint, render_template
from flask_login import current_user,login_required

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
    return render_template("tasks.html", user=current_user)


@bp.get("/progress")
@login_required
def progress():
    return render_template("progress.html", user=current_user)


@bp.get("/groups")
@login_required
def groups():
    return render_template("groups.html", user=current_user)
