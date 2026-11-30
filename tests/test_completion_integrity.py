"""Regression tests for task completion and XP integrity."""

from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import Task, TaskCompletion, User


@pytest.fixture
def logged_in_user(client):
    user = User(
        username="integritytester",
        email="integrity@example.com",
    )
    user.set_password("SecurePassword123!")

    db.session.add(user)
    db.session.commit()

    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True

    return user


def test_standalone_task_without_deadline_can_be_completed(client, logged_in_user):
    today = datetime.now(timezone.utc).date()

    task = Task(
        user_id=logged_in_user.id,
        title="No deadline task",
        description="Complete whenever ready",
        difficulty="medium",
        priority="medium",
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        f"/complete_task/{task.id}",
        data={
            "date": today.isoformat(),
            "return_to": "tasks",
        },
    )

    assert response.status_code == 303

    db.session.refresh(task)
    assert task.status == "completed"

    completion = db.session.execute(
        db.select(TaskCompletion).where(TaskCompletion.task_id == task.id)
    ).scalar_one()

    assert completion.points_awarded == 25


def test_standalone_overdue_task_can_be_completed(client, logged_in_user):
    today = datetime.now(timezone.utc).date()
    yesterday = today - timedelta(days=1)

    task = Task(
        user_id=logged_in_user.id,
        title="Overdue task",
        description="Finish overdue work",
        deadline=datetime.combine(
            yesterday,
            datetime.min.time(),
        ),
        created_at=datetime.now(timezone.utc) - timedelta(days=2),
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        f"/complete_task/{task.id}",
        data={
            "date": today.isoformat(),
            "return_to": "tasks",
        },
    )

    assert response.status_code == 303

    db.session.refresh(task)
    assert task.status == "completed"


def test_recurring_task_cannot_award_xp_before_creation(client, logged_in_user):
    today = datetime.now(timezone.utc).date()
    yesterday = today - timedelta(days=1)

    task = Task(
        user_id=logged_in_user.id,
        title="Daily recurring task",
        description="Earn XP legitimately",
        recurrence="daily",
        created_at=datetime.now(timezone.utc),
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        f"/complete_task/{task.id}",
        data={"date": yesterday.isoformat()},
    )

    assert response.status_code == 400

    db.session.refresh(task)
    assert task.status == "pending"

    completions = (
        db.session.execute(db.select(TaskCompletion).where(TaskCompletion.task_id == task.id))
        .scalars()
        .all()
    )

    assert completions == []
