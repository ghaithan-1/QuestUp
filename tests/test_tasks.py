from datetime import datetime

import pytest

from app.extensions import db
from app.models import Task, TaskCompletion, User
from app.services.scoring import calculate_task_points

pytestmark = pytest.mark.usefixtures("historical_task_creation")


@pytest.fixture
def task_owner(client):
    """Create two users and log in as the first user."""

    owner = User(
        username="taskowner",
        email="owner@example.com",
    )
    owner.set_password("ValidPassword123!")

    other = User(
        username="anotheruser",
        email="other@example.com",
    )
    other.set_password("ValidPassword123!")

    db.session.add_all([owner, other])
    db.session.commit()

    with client.session_transaction() as session:
        session["_user_id"] = str(owner.id)
        session["_fresh"] = True

    return owner, other


@pytest.mark.parametrize(
    "difficulty,priority,expected",
    [
        ("low", "low", 10),
        ("medium", "medium", 25),
        ("high", "high", 40),
        ("high", "low", 30),
        ("low", "high", 20),
    ],
)
def test_scoring_calculation(difficulty, priority, expected):
    assert calculate_task_points(difficulty, priority) == expected


def test_complete_task_awards_points(client, task_owner):
    owner, _ = task_owner

    task = Task(
        user_id=owner.id,
        title="Complete assignment",
        description="Finish the report",
        difficulty="high",
        priority="high",
        deadline=datetime(2026, 2, 28),
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        f"/complete_task/{task.id}",
        data={"date": "2026-02-28"},
    )

    assert response.status_code == 303

    db.session.refresh(task)

    assert task.status == "completed"

    completion = db.session.execute(
        db.select(TaskCompletion).where(TaskCompletion.task_id == task.id)
    ).scalar_one()

    assert completion.user_id == owner.id
    assert completion.points_awarded == 40


def test_task_cannot_be_completed_twice(client, task_owner):
    owner, _ = task_owner

    task = Task(
        user_id=owner.id,
        title="One-time quest",
        description="Complete once",
        difficulty="medium",
        priority="medium",
        deadline=datetime(2026, 2, 28),
    )

    db.session.add(task)
    db.session.commit()

    path = f"/complete_task/{task.id}"

    first_response = client.post(
        path,
        data={"date": "2026-02-28"},
    )

    second_response = client.post(
        path,
        data={"date": "2026-02-28"},
    )

    assert first_response.status_code == 303
    assert second_response.status_code == 303

    completions = (
        db.session.execute(db.select(TaskCompletion).where(TaskCompletion.task_id == task.id))
        .scalars()
        .all()
    )

    assert len(completions) == 1
    assert completions[0].points_awarded == 25


def test_cannot_complete_another_users_task(client, task_owner):
    _, other = task_owner

    task = Task(
        user_id=other.id,
        title="Private task",
        description="Not yours",
        difficulty="high",
        priority="high",
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        f"/complete_task/{task.id}",
        data={"date": "2026-02-28"},
    )

    assert response.status_code == 404

    db.session.refresh(task)

    assert task.status == "pending"


def test_completed_task_cannot_be_edited(client, task_owner):
    owner, _ = task_owner

    task = Task(
        user_id=owner.id,
        title="Finished task",
        description="Already completed",
        difficulty="low",
        priority="low",
        status="completed",
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        "/modify_task",
        data={
            "task_id": task.id,
            "title": "Changed title",
            "description": "Changed description",
            "difficulty": "high",
            "priority": "high",
        },
    )

    assert response.status_code == 409

    db.session.refresh(task)

    assert task.title == "Finished task"


def test_completed_task_soft_deletion_preserves_xp(client, task_owner):
    owner, _ = task_owner

    task = Task(
        user_id=owner.id,
        title="Completed quest",
        description="Should preserve XP",
        difficulty="low",
        priority="high",
        status="completed",
    )

    db.session.add(task)
    db.session.flush()

    completion = TaskCompletion(
        task_id=task.id,
        user_id=owner.id,
        points_awarded=20,
    )

    db.session.add(completion)
    db.session.commit()

    response = client.post(f"/delete_task/{task.id}")

    assert response.status_code == 303

    db.session.refresh(task)

    assert task.is_deleted is True

    saved_completion = db.session.execute(
        db.select(TaskCompletion).where(TaskCompletion.task_id == task.id)
    ).scalar_one()

    assert saved_completion.points_awarded == 20


def test_create_task_with_deadline(client, task_owner):
    owner, _ = task_owner

    response = client.post(
        "/create_task",
        data={
            "title": "Deadline task",
            "description": "Finish before deadline",
            "difficulty": "medium",
            "priority": "high",
            "due_date": "2026-11-30",
        },
    )

    assert response.status_code == 302

    task = db.session.execute(db.select(Task).where(Task.title == "Deadline task")).scalar_one()

    assert task.user_id == owner.id
    assert task.deadline is not None
    assert task.deadline.date().isoformat() == "2026-11-30"


def test_create_task_rejects_invalid_deadline(client, task_owner):
    response = client.post(
        "/create_task",
        data={
            "title": "Invalid deadline",
            "description": "Invalid date test",
            "difficulty": "low",
            "priority": "low",
            "due_date": "not-a-date",
        },
    )

    assert response.status_code == 400

    task = db.session.execute(
        db.select(Task).where(Task.title == "Invalid deadline")
    ).scalar_one_or_none()

    assert task is None


def test_edit_task_deadline(client, task_owner):
    owner, _ = task_owner

    task = Task(
        user_id=owner.id,
        title="Original deadline",
        description="Deadline editing test",
        difficulty="medium",
        priority="medium",
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        "/modify_task",
        data={
            "task_id": task.id,
            "title": task.title,
            "description": task.description,
            "difficulty": "medium",
            "priority": "medium",
            "due_date": "2026-12-05",
        },
    )

    assert response.status_code == 302

    db.session.refresh(task)

    assert task.deadline is not None
    assert task.deadline.date().isoformat() == "2026-12-05"


def test_remove_task_deadline(client, task_owner):
    owner, _ = task_owner

    task = Task(
        user_id=owner.id,
        title="Remove deadline",
        description="Deadline removal test",
        difficulty="low",
        priority="low",
    )

    db.session.add(task)
    db.session.commit()

    client.post(
        "/modify_task",
        data={
            "task_id": task.id,
            "title": task.title,
            "description": task.description,
            "difficulty": "low",
            "priority": "low",
            "due_date": "2026-12-10",
        },
    )

    response = client.post(
        "/modify_task",
        data={
            "task_id": task.id,
            "title": task.title,
            "description": task.description,
            "difficulty": "low",
            "priority": "low",
            "due_date": "",
        },
    )
    assert response.status_code == 302

    db.session.refresh(task)

    assert task.deadline is None
