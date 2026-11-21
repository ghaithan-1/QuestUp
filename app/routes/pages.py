from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@bp.get("/tasks")
def tasks():
    return render_template("tasks.html")


@bp.get("/progress")
def progress():
    return render_template("progress.html")


@bp.get("/groups")
def groups():
    return render_template("groups.html")
