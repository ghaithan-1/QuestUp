import re

import pytest

from app.extensions import db
from app.models import User


def test_registration_rejects_missing_csrf_token(app, client):
    """Registration must reject POST requests without a CSRF token."""

    app.config["WTF_CSRF_ENABLED"] = True

    response = client.post(
        "/register",
        data={
            "username": "securitytest",
            "email": "security@example.com",
            "password": "SecurePassword123!",
        },
    )

    assert response.status_code == 400

    user = db.session.execute(
        db.select(User).where(User.email == "security@example.com")
    ).scalar_one_or_none()

    assert user is None


def test_registration_accepts_valid_csrf_token(app, client):
    """Registration should accept a valid CSRF token."""

    app.config["WTF_CSRF_ENABLED"] = True

    response = client.get("/register")

    assert response.status_code == 200

    html = response.get_data(as_text=True)

    match = re.search(
        r'name="csrf_token"\s+value="([^"]+)"',
        html,
    )

    assert match is not None, "CSRF token missing from registration form"

    csrf_token = match.group(1)

    response = client.post(
        "/register",
        data={
            "username": "validuser",
            "email": "valid@example.com",
            "password": "SecurePassword123!",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 302

    user = db.session.execute(
        db.select(User).where(User.email == "valid@example.com")
    ).scalar_one_or_none()

    assert user is not None
    assert user.username == "validuser"


@pytest.mark.parametrize(
    "username,email,password",
    [
        ("ab", "valid@example.com", "ValidPassword123!"),
        ("invalid username", "valid@example.com", "ValidPassword123!"),
        ("validuser", "invalid-email", "ValidPassword123!"),
        ("validuser", "valid@example.com", "123"),
        ("validuser", "valid@example.com", "x" * 129),
    ],
)
def test_registration_rejects_invalid_input(client, username, email, password):
    response = client.post(
        "/register",
        data={
            "username": username,
            "email": email,
            "password": password,
        },
    )

    assert response.status_code == 400

    users = db.session.execute(db.select(User)).scalars().all()
    assert users == []


def test_registration_normalizes_email(client):
    response = client.post(
        "/register",
        data={
            "username": "newuser",
            "email": "NEWUSER@EXAMPLE.COM",
            "password": "ValidPassword123!",
        },
    )

    assert response.status_code == 302

    user = db.session.execute(db.select(User).where(User.username == "newuser")).scalar_one()

    assert user.email == "newuser@example.com"


def test_duplicate_registration_is_rejected(client):
    data = {
        "username": "duplicateuser",
        "email": "duplicate@example.com",
        "password": "ValidPassword123!",
    }

    first_response = client.post("/register", data=data)
    second_response = client.post("/register", data=data)

    assert first_response.status_code == 302
    assert second_response.status_code == 400


def test_login_with_valid_credentials(client):
    client.post(
        "/register",
        data={
            "username": "loginuser",
            "email": "login@example.com",
            "password": "ValidPassword123!",
        },
    )

    response = client.post(
        "/login",
        data={
            "email": "login@example.com",
            "password": "ValidPassword123!",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Welcome, loginuser!" in response.data


def test_login_rejects_incorrect_password(client):
    client.post(
        "/register",
        data={
            "username": "loginuser",
            "email": "login@example.com",
            "password": "ValidPassword123!",
        },
    )

    response = client.post(
        "/login",
        data={
            "email": "login@example.com",
            "password": "IncorrectPassword",
        },
    )

    assert response.status_code == 401
    assert b"Invalid email or password." in response.data


def test_logout_invalidates_session(client):
    client.post(
        "/register",
        data={
            "username": "logoutuser",
            "email": "logout@example.com",
            "password": "ValidPassword123!",
        },
    )

    client.post(
        "/login",
        data={
            "email": "logout@example.com",
            "password": "ValidPassword123!",
        },
    )

    logout_response = client.post("/logout")

    assert logout_response.status_code == 302

    dashboard_response = client.get("/dashboard")

    assert dashboard_response.status_code == 302
    assert "/login" in dashboard_response.headers["Location"]


def test_logout_does_not_allow_get(client):
    response = client.get("/logout")

    assert response.status_code == 405
