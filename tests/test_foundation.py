from datetime import date, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Group, GroupMember, Task, User


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok", "application": "QuestUp"}


def test_public_pages_load(client):
    for path in ("/", "/login", "/register"):
        assert client.get(path).status_code == 200


def test_protected_pages_require_login(client):
    for path in ("/dashboard", "/tasks", "/progress", "/groups"):
        response = client.get(path)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


def test_protected_pages_load_when_logged_in(client, task_user):
    for path in ("/dashboard", "/tasks", "/progress", "/groups"):
        assert client.get(path).status_code == 200


def test_unknown_route_returns_404(client):
    assert client.get("/not-a-route").status_code == 404


def test_passwords_are_hashed(app):
    with app.app_context():
        user = User(username="abhinav", email="abhinav@example.com")
        user.set_password("example-password-for-testing")
        db.session.add(user)
        db.session.commit()
        assert user.password_hash != "example-password-for-testing"
        assert user.check_password("example-password-for-testing")
        assert not user.check_password("incorrect")


def test_tasks_link_to_correct_owner(app):
    with app.app_context():
        user = User(username="anthony", email="anthony@example.com")
        user.set_password("example-password-for-testing")
        db.session.add(user)
        db.session.flush()
        task = Task(user_id=user.id, title="Prepare presentation", difficulty="high")
        db.session.add(task)
        db.session.commit()
        assert task.owner.username == "anthony"
        assert user.tasks[0].title == "Prepare presentation"


def test_duplicate_group_membership_is_rejected(app):
    with app.app_context():
        user = User(username="friend", email="friend@example.com")
        user.set_password("example-password-for-testing")
        db.session.add(user)
        db.session.flush()
        group = Group(owner_id=user.id, name="Study buddies", invite_code="STUDY1")
        db.session.add(group)
        db.session.flush()
        db.session.add_all(
            [
                GroupMember(group_id=group.id, user_id=user.id),
                GroupMember(group_id=group.id, user_id=user.id),
            ]
        )
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


@pytest.fixture
def task_user(client):
    user = User(username="quester", email="quester@example.com")
    user.set_password("example-password-for-testing")
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add_all([user, other])
    db.session.flush()
    db.session.add(Task(user_id=other.id, title="Private task", description="Not yours"))
    db.session.commit()
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True
    return user


@pytest.mark.parametrize("difficulty", ["low", "medium", "high"])
def test_create_task_is_saved_and_shown_only_to_owner(client, task_user, difficulty):
    response = client.post(
        "/create_task",
        data={
            "title": "Write report",
            "description": "Finish the first draft",
            "priority": "high",
            "difficulty": difficulty,
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Write report" in response.data
    assert b"Finish the first draft" in response.data
    assert b"High priority" in response.data
    assert b"Private task" not in response.data
    task = db.session.execute(db.select(Task).where(Task.title == "Write report")).scalar_one()
    assert task.user_id == task_user.id
    assert task.priority == "high"
    assert task.difficulty == difficulty


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": " "},
        {"title": "x" * 161},
        {"description": " "},
        {"priority": "invalid"},
        {"difficulty": "invalid"},
    ],
)
def test_invalid_task_is_not_saved(client, task_user, overrides):
    data = {"title": "Quest", "description": "Details", "priority": "low", "difficulty": "low"}
    data.update(overrides)
    response = client.post("/create_task", data=data)
    assert response.status_code == 400
    assert b'role="alert"' in response.data
    assert (
        db.session.execute(db.select(Task).where(Task.user_id == task_user.id)).scalars().all()
        == []
    )


def test_task_creation_requires_login(client):
    response = client.post("/create_task", data={"title": "Quest"})
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.fixture
def editable_task(task_user):
    task = Task(
        user_id=task_user.id,
        title="Original quest",
        description="Original details",
        priority="high",
        difficulty="medium",
    )
    db.session.add(task)
    db.session.commit()
    return task


def test_modify_task_from_list_and_save(client, editable_task):
    task_id = editable_task.id
    response = client.get("/tasks")
    assert f'href="/modify_task?task_id={task_id}"'.encode() in response.data

    response = client.get("/modify_task", query_string={"task_id": task_id})
    assert response.status_code == 200
    assert f'name="task_id" value="{task_id}"'.encode() in response.data
    assert b'value="Original quest"' in response.data
    assert b">Original details</textarea>" in response.data
    assert b'value="high" selected' in response.data
    assert b'value="medium" selected' in response.data

    response = client.post(
        "/modify_task",
        data={
            "task_id": task_id,
            "title": "Updated quest",
            "description": "Updated details",
            "priority": "low",
            "difficulty": "high",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Updated quest" in response.data
    task = db.session.get(Task, task_id)
    assert (task.title, task.description, task.priority, task.difficulty) == (
        "Updated quest",
        "Updated details",
        "low",
        "high",
    )


def test_modify_task_validation_retains_fields_and_allows_retry(client, editable_task):
    task_id = editable_task.id
    data = {
        "task_id": task_id,
        "title": " ",
        "description": "New details",
        "priority": "medium",
        "difficulty": "high",
    }
    response = client.post("/modify_task", data=data)
    assert response.status_code == 400
    assert b'role="alert"' in response.data
    assert f'name="task_id" value="{task_id}"'.encode() in response.data
    assert b">New details</textarea>" in response.data
    assert b'value="medium" selected' in response.data
    assert editable_task.title == "Original quest"

    data["title"] = "Valid title"
    assert client.post("/modify_task", data=data).status_code == 302
    assert db.session.get(Task, task_id).title == "Valid title"


def test_modify_task_rejects_invalid_priority(client, editable_task):
    response = client.post(
        "/modify_task",
        data={
            "task_id": editable_task.id,
            "title": "Changed quest",
            "description": "Changed details",
            "priority": "invalid",
            "difficulty": "high",
        },
    )
    assert response.status_code == 400
    assert b"Choose a valid priority and difficulty." in response.data
    assert f'name="task_id" value="{editable_task.id}"'.encode() in response.data
    assert editable_task.title == "Original quest"


def test_modify_task_rejects_other_users_and_missing_tasks(client, task_user):
    other_task = db.session.execute(
        db.select(Task).where(Task.title == "Private task")
    ).scalar_one()
    for task_id in (other_task.id, 999999, "", "invalid"):
        assert client.get("/modify_task", query_string={"task_id": task_id}).status_code == 404
        assert client.post("/modify_task", data={"task_id": task_id}).status_code == 404
    assert other_task.title == "Private task"


def test_modify_task_requires_login(client):
    for response in (
        client.get("/modify_task", query_string={"task_id": 1}),
        client.post("/modify_task", data={"task_id": 1}),
    ):
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


@pytest.mark.parametrize(
    ("schedule", "expected"),
    [
        ({}, (None, "none", None, None)),
        ({"due_date": "2026-12-25"}, (datetime(2026, 12, 25), "none", None, None)),
        ({"is_recurring": "on", "recurrence": "daily"}, (None, "daily", None, None)),
        (
            {"is_recurring": "on", "recurrence": "weekly", "recurrence_start": "2026-12-25"},
            (None, "weekly", None, date(2026, 12, 25)),
        ),
        (
            {"is_recurring": "on", "recurrence": "monthly", "recurrence_start": "2026-12-25"},
            (None, "monthly", None, date(2026, 12, 25)),
        ),
        (
            {"is_recurring": "on", "recurrence": "weekdays", "recurrence_days": ["fri", "mon"]},
            (None, "weekly", "mon,fri", None),
        ),
    ],
)
def test_create_task_schedule(client, task_user, schedule, expected):
    data = {"title": "Scheduled", "description": "Details", "priority": "low", "difficulty": "low"}
    data.update(schedule)
    assert client.post("/create_task", data=data).status_code == 302
    task = db.session.execute(db.select(Task).where(Task.title == "Scheduled")).scalar_one()
    assert (task.deadline, task.recurrence, task.recurrence_days, task.recurrence_start) == expected


@pytest.mark.parametrize(
    "schedule",
    [
        {"due_date": "2026-02-30"},
        {"is_recurring": "on", "recurrence": "daily", "due_date": "2026-12-25"},
        {"is_recurring": "on", "recurrence": "yearly"},
        {"is_recurring": "on", "recurrence": "weekly"},
        {"is_recurring": "on", "recurrence": "monthly", "recurrence_start": "2026-02-30"},
        {"is_recurring": "on", "recurrence": "daily", "recurrence_start": "2026-12-25"},
        {"is_recurring": "on", "recurrence": "weekdays"},
        {"is_recurring": "on", "recurrence": "weekdays", "recurrence_days": ["noday"]},
        {"is_recurring": "on", "recurrence": "daily", "recurrence_days": ["mon"]},
        {"recurrence": "weekly"},
    ],
)
def test_invalid_schedule_is_rejected(client, editable_task, schedule):
    data = {
        "task_id": editable_task.id,
        "title": "Changed",
        "description": "Details",
        "priority": "low",
        "difficulty": "low",
    }
    data.update(schedule)
    for path in ("/create_task", "/modify_task"):
        submitted = data.copy()
        if path == "/create_task":
            del submitted["task_id"]
        response = client.post(path, data=submitted)
        assert response.status_code == 400
        assert b'role="alert"' in response.data
    assert editable_task.title == "Original quest"


def test_edit_schedule_and_switch_to_due_date(client, editable_task):
    data = {
        "task_id": editable_task.id,
        "title": "Quest",
        "description": "Details",
        "priority": "low",
        "difficulty": "low",
        "is_recurring": "on",
        "recurrence": "weekdays",
        "recurrence_days": ["mon", "wed"],
    }
    assert client.post("/modify_task", data=data).status_code == 302
    response = client.get("/modify_task", query_string={"task_id": editable_task.id})
    assert b'value="weekdays" selected' in response.data
    assert b'value="mon" checked' in response.data
    assert b'value="wed" checked' in response.data

    del data["is_recurring"]
    del data["recurrence"]
    del data["recurrence_days"]
    data["due_date"] = "2026-12-25"
    assert client.post("/modify_task", data=data).status_code == 302
    assert editable_task.deadline == datetime(2026, 12, 25)
    assert editable_task.recurrence == "none"
    assert editable_task.recurrence_days is None
    response = client.get("/modify_task", query_string={"task_id": editable_task.id})
    assert b'value="2026-12-25"' in response.data


def test_schedule_selection_survives_validation_error(client, task_user):
    response = client.post(
        "/create_task",
        data={
            "title": "",
            "description": "Details",
            "priority": "low",
            "difficulty": "low",
            "is_recurring": "on",
            "recurrence": "weekdays",
            "recurrence_days": ["tue", "thu"],
        },
    )
    assert response.status_code == 400
    assert b'value="on" checked' in response.data
    assert b'value="weekdays" selected' in response.data
    assert b'value="tue" checked' in response.data
    assert b'value="thu" checked' in response.data


def test_dashboard_shows_only_owned_pending_tasks_scheduled_today(client, task_user):
    other_task = db.session.execute(
        db.select(Task).where(Task.title == "Private task")
    ).scalar_one()
    other_task.recurrence = "daily"
    tasks = [
        Task(title="Due today", deadline=datetime(2026, 2, 28)),
        Task(title="Overdue", deadline=datetime(2026, 2, 27)),
        Task(title="Due tomorrow", deadline=datetime(2026, 3, 1)),
        Task(title="Unscheduled"),
        Task(title="Completed today", deadline=datetime(2026, 2, 28), status="completed"),
        Task(title="Daily", recurrence="daily"),
        Task(title="Chosen day", recurrence="weekly", recurrence_days="mon,sat"),
        Task(title="Other day", recurrence="weekly", recurrence_days="sun"),
        Task(title="Weekly", recurrence="weekly", recurrence_start=date(2026, 2, 21)),
        Task(title="Other week day", recurrence="weekly", recurrence_start=date(2026, 2, 22)),
        Task(title="Future start", recurrence="weekly", recurrence_start=date(2026, 3, 7)),
        Task(title="Monthly end", recurrence="monthly", recurrence_start=date(2026, 1, 31)),
        Task(title="Other month day", recurrence="monthly", recurrence_start=date(2026, 1, 27)),
        Task(title="Needs start", recurrence="monthly"),
        Task(title="Completed recurring", recurrence="daily", status="completed"),
    ]
    for task in tasks:
        task.user_id = task_user.id
        task.description = "Details"
    db.session.add_all(tasks)
    db.session.commit()

    response = client.get("/dashboard", query_string={"date": "2026-02-28"})
    assert response.status_code == 200
    content = response.get_data(as_text=True)
    one_time = content.split("<h3>One-time tasks</h3>", 1)[1].split("<h3>Recurring tasks</h3>", 1)[
        0
    ]
    recurring = content.split("<h3>Recurring tasks</h3>", 1)[1].split(
        "<h3>Start date needed</h3>", 1
    )[0]
    assert "Due today" in one_time
    for title in ("Daily", "Chosen day", "Weekly", "Monthly end"):
        assert title in recurring
    assert "Needs start" in content.split("<h3>Start date needed</h3>", 1)[1]
    for title in (
        "Overdue",
        "Due tomorrow",
        "Unscheduled",
        "Completed today",
        "Other day",
        "Other week day",
        "Future start",
        "Other month day",
        "Completed recurring",
        "Private task",
    ):
        assert title not in content


@pytest.mark.parametrize(
    ("today", "visible"),
    [("2028-02-28", False), ("2028-02-29", True), ("2027-02-28", True), ("2027-03-31", True)],
)
def test_monthly_task_uses_last_day_in_short_months(client, task_user, today, visible):
    db.session.add(
        Task(
            user_id=task_user.id,
            title="Month end quest",
            description="Details",
            recurrence="monthly",
            recurrence_start=date(2027, 1, 31),
        )
    )
    db.session.commit()
    response = client.get("/dashboard", query_string={"date": today})
    assert (b"Month end quest" in response.data) is visible


def test_dashboard_rejects_invalid_date(client, task_user):
    assert client.get("/dashboard", query_string={"date": "2026-02-30"}).status_code == 400


def test_weekly_recurrence_start_can_be_edited(client, editable_task):
    data = {
        "task_id": editable_task.id,
        "title": "Weekly",
        "description": "Details",
        "priority": "low",
        "difficulty": "low",
        "is_recurring": "on",
        "recurrence": "weekly",
        "recurrence_start": "2026-12-25",
    }
    assert client.post("/modify_task", data=data).status_code == 302
    assert editable_task.recurrence_start == date(2026, 12, 25)
    response = client.get("/modify_task", query_string={"task_id": editable_task.id})
    assert b'name="recurrence_start" value="2026-12-25"' in response.data

    data["recurrence"] = "daily"
    del data["recurrence_start"]
    assert client.post("/modify_task", data=data).status_code == 302
    assert editable_task.recurrence_start is None
