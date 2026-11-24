from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User

bp = Blueprint("auth", __name__)


@bp.get("/login")
def login():
    return render_template("auth/login.html")


@bp.get("/register")
def register():
    return render_template("auth/register.html")


@bp.post("/register")
def create_user():
    username = request.form.get("username")
    email = request.form.get("email")
    password = request.form.get("password")

    if not username or not email or not password:
        return render_template("auth/register.html", error="All fields are required.")

    user = User(username=username, email=email)
    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return render_template("auth/register.html", error="Username or email already exists.")

    return redirect(url_for("auth.login"))


@bp.post("/login")
def authenticate_user():
    email = request.form.get("email")
    password = request.form.get("password")

    if not email or not password:
        return render_template("auth/login.html", error="All fields are required.")

    user = User.query.filter_by(email=email).first()
    if user is None:
        return render_template("auth/login.html", error="Invalid email")
    if not user.check_password(password):
        return render_template("auth/login.html", error="Invalid password.")

    login_user(user)

    return redirect(url_for("pages.dashboard"))


@bp.get("/logout")
def logout():
    logout_user()
    return redirect(url_for("pages.index"))
