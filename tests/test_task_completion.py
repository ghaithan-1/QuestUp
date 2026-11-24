from datetime import date, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Task, TaskCompletion, User


@pytest.fixture
def owner(client):
    user = User(username="quester", email="quester@example.com")
    user.set_password("example-password-for-testing")
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True
    return user


def test_complete_one_time_task_is_persistent_and_idempotent(client, owner):
    task = Task(
        user_id=owner.id,
        title="One-time quest",
        description="Details",
        deadline=datetime(2026, 2, 28),
    )
    db.session.add(task)
    db.session.commit()
    path = f"/complete_task/{task.id}"
    page = client.get("/dashboard", query_string={"date": "2026-02-28"})
    assert b'aria-label="Complete One-time quest"' in page.data
    assert f'action="{path}"'.encode() in page.data

    response = client.post(path, data={"date": "2026-02-28"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Quest completed." in response.data
    assert b"One-time quest" not in response.data
    assert task.status == "completed"
    assert b"Completed" in client.get("/tasks").data

    assert client.post(path, data={"date": "2026-02-28"}).status_code == 303
    records = db.session.execute(db.select(TaskCompletion)).scalars().all()
    assert len(records) == 1
    assert records[0].task_id == task.id
    assert records[0].points_awarded == 0


@pytest.mark.parametrize(
    ("recurrence", "days", "start", "first", "next_date"),
    [
        ("daily", None, None, "2026-02-28", "2026-03-01"),
        ("weekly", "sat,sun", None, "2026-02-28", "2026-03-01"),
        ("weekly", None, date(2026, 2, 21), "2026-02-28", "2026-03-07"),
        ("monthly", None, date(2026, 1, 31), "2026-02-28", "2026-03-31"),
    ],
)
def test_recurring_completion_hides_only_the_completed_occurrence(
    client, owner, recurrence, days, start, first, next_date
):
    task = Task(
        user_id=owner.id,
        title="Recurring quest",
        description="Details",
        recurrence=recurrence,
        recurrence_days=days,
        recurrence_start=start,
    )
    db.session.add(task)
    db.session.commit()
    path = f"/complete_task/{task.id}"
    assert (
        b'aria-label="Complete Recurring quest"'
        in client.get("/dashboard", query_string={"date": first}).data
    )
    assert client.post(path, data={"date": first}).status_code == 303
    assert b"Recurring quest" not in client.get("/dashboard", query_string={"date": first}).data
    assert task.status == "pending"
    assert client.post(path, data={"date": first}).status_code == 303
    assert b"Recurring quest" in client.get("/dashboard", query_string={"date": next_date}).data
    assert client.post(path, data={"date": next_date}).status_code == 303
    records = (
        db.session.execute(db.select(TaskCompletion).where(TaskCompletion.task_id == task.id))
        .scalars()
        .all()
    )
    assert {record.occurrence_date for record in records} == {
        date.fromisoformat(first),
        date.fromisoformat(next_date),
    }


def test_completion_rejects_other_users_and_invalid_dates(client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    other_task = Task(user_id=other.id, title="Private", description="Details", recurrence="daily")
    task = Task(
        user_id=owner.id,
        title="Weekly",
        description="Details",
        recurrence="weekly",
        recurrence_start=date(2026, 2, 21),
    )
    db.session.add_all([task, other_task])
    db.session.commit()
    path = f"/complete_task/{task.id}"
    assert client.get(path).status_code == 405
    assert (
        client.post(f"/complete_task/{other_task.id}", data={"date": "2026-02-28"}).status_code
        == 404
    )
    assert client.post("/complete_task/999999", data={"date": "2026-02-28"}).status_code == 404
    for invalid_date in ("", "invalid", "2026-02-30", "2026-03-01"):
        assert client.post(path, data={"date": invalid_date}).status_code == 400
    assert task.status == "pending"
    assert db.session.execute(db.select(TaskCompletion)).scalars().all() == []


def test_completion_requires_login(client):
    response = client.post("/complete_task/1", data={"date": "2026-02-28"})
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_recurring_completion_is_unique_per_date(owner):
    task = Task(user_id=owner.id, title="Daily", description="Details", recurrence="daily")
    db.session.add(task)
    db.session.flush()
    db.session.add_all(
        [
            TaskCompletion(
                task_id=task.id,
                user_id=owner.id,
                occurrence_date=date(2026, 2, 28),
                points_awarded=0,
            ),
            TaskCompletion(
                task_id=task.id,
                user_id=owner.id,
                occurrence_date=date(2026, 2, 28),
                points_awarded=0,
            ),
        ]
    )
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_task_archive_link_and_completed_one_time_tasks(client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    completed = Task(
        user_id=owner.id, title="Finished quest", description="Details", status="completed"
    )
    older = Task(user_id=owner.id, title="Earlier quest", description="Details", status="completed")
    no_history = Task(
        user_id=owner.id, title="No timestamp", description="Details", status="completed"
    )
    recurring = Task(
        user_id=owner.id, title="Recurring quest", description="Details", recurrence="daily"
    )
    pending = Task(user_id=owner.id, title="Pending quest", description="Details")
    private = Task(
        user_id=other.id, title="Private quest", description="Details", status="completed"
    )
    db.session.add_all([completed, older, no_history, recurring, pending, private])
    db.session.flush()
    db.session.add_all(
        [
            TaskCompletion(
                task_id=completed.id,
                user_id=owner.id,
                points_awarded=0,
                completed_at=datetime(2026, 11, 24, 15, 30),
            ),
            TaskCompletion(
                task_id=older.id,
                user_id=owner.id,
                points_awarded=0,
                completed_at=datetime(2026, 11, 20, 12, 0),
            ),
            TaskCompletion(
                task_id=recurring.id,
                user_id=owner.id,
                points_awarded=0,
                occurrence_date=date(2026, 11, 24),
            ),
        ]
    )
    db.session.commit()

    assert b'href="/task_archive"' in client.get("/tasks").data
    response = client.get("/task_archive")
    assert response.status_code == 200
    assert b"Finished quest" in response.data
    assert b"Completed on: 2026-11-24 15:30 UTC" in response.data
    assert response.data.index(b"Finished quest") < response.data.index(b"Earlier quest")
    assert b"No timestamp" in response.data
    assert b"Completion date unavailable" in response.data
    assert b"Recurring quest" not in response.data
    assert b"Pending quest" not in response.data
    assert b"Private quest" not in response.data
    assert b'href="/tasks"' in response.data


def test_task_archive_empty_state(client, owner):
    assert b"No quests completed yet" in client.get("/task_archive").data


def test_task_archive_requires_login(client):
    response = client.get("/task_archive")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
