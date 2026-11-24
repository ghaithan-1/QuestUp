import re

from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User

bp = Blueprint("auth", __name__)

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,50}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.get("/login")
def login():
    return render_template("auth/login.html")


@bp.get("/register")
def register():
    return render_template("auth/register.html")


@bp.post("/register")
def create_user():
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not USERNAME_PATTERN.fullmatch(username):
        return render_template(
            "auth/register.html",
            error=(
                "Username must be 3–50 characters and contain only "
                "letters, numbers, or underscores."
            ),
        ), 400

    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        return render_template(
            "auth/register.html",
            error="Enter a valid email address.",
        ), 400

    if not 8 <= len(password) <= 128:
        return render_template(
            "auth/register.html",
            error="Password must contain between 8 and 128 characters.",
        ), 400

    user = User(username=username, email=email)
    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return render_template(
            "auth/register.html",
            error="Username or email already exists.",
        ), 400

    return redirect(url_for("auth.login"))


@bp.post("/login")
def authenticate_user():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        return render_template(
            "auth/login.html",
            error="All fields are required.",
        ), 400

    user = User.query.filter_by(email=email).first()

    if user is None or not user.check_password(password):
        return render_template(
            "auth/login.html",
            error="Invalid email or password.",
        ), 401

    login_user(user)

    return redirect(url_for("pages.dashboard"))


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("pages.index"))
