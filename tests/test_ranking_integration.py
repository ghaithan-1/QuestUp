"""Integration tests for QuestUp XP and ranking."""

from datetime import datetime

import pytest

from app.extensions import db
from app.models import Task, TaskCompletion, User
from app.services.progression import get_user_lifetime_xp
from app.services.ranking import calculate_rank

pytestmark = pytest.mark.usefixtures("historical_task_creation")


@pytest.fixture
def ranking_user(client):
    """Create and authenticate a user for ranking tests."""

    user = User(
        username="rankingtester",
        email="ranking@example.com",
    )
    user.set_password("ValidPassword123!")

    db.session.add(user)
    db.session.commit()

    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True

    return user


def add_completed_task(user_id, points):
    """Create a completed task with an XP record."""

    task = Task(
        user_id=user_id,
        title=f"Completed quest worth {points} XP",
        description="Ranking integration test",
        status="completed",
        difficulty="low",
        priority="low",
    )

    db.session.add(task)
    db.session.flush()

    db.session.add(
        TaskCompletion(
            task_id=task.id,
            user_id=user_id,
            points_awarded=points,
        )
    )

    db.session.commit()

    return task


def test_new_user_starts_as_beginner(client, ranking_user):
    xp = get_user_lifetime_xp(ranking_user.id)
    rank = calculate_rank(xp)

    assert xp == 0
    assert rank["rank"] == "Beginner"

    dashboard = client.get("/dashboard")
    progress = client.get("/progress")

    assert dashboard.status_code == 200
    assert progress.status_code == 200

    assert b"Beginner" in dashboard.data
    assert b"Beginner" in progress.data


def test_completed_task_updates_rank(client, ranking_user):
    """A real task completion must advance the user's rank."""

    add_completed_task(ranking_user.id, 90)

    assert get_user_lifetime_xp(ranking_user.id) == 90
    assert calculate_rank(90)["rank"] == "Beginner"

    task = Task(
        user_id=ranking_user.id,
        title="Reach Apprentice",
        description="Earn the remaining XP",
        difficulty="low",
        priority="low",
        deadline=datetime(2026, 2, 28),
    )

    db.session.add(task)
    db.session.commit()

    response = client.post(
        f"/complete_task/{task.id}",
        data={"date": "2026-02-28"},
    )

    assert response.status_code == 303

    xp = get_user_lifetime_xp(ranking_user.id)

    assert xp == 100
    assert calculate_rank(xp)["rank"] == "Apprentice"

    dashboard = client.get("/dashboard")
    progress = client.get("/progress")

    assert dashboard.status_code == 200
    assert progress.status_code == 200

    assert b"Apprentice" in dashboard.data
    assert b"Apprentice" in progress.data


def test_duplicate_completion_does_not_award_more_xp(client, ranking_user):
    task = Task(
        user_id=ranking_user.id,
        title="Complete only once",
        description="Prevent duplicate XP",
        difficulty="medium",
        priority="medium",
        deadline=datetime(2026, 2, 28),
    )

    db.session.add(task)
    db.session.commit()

    path = f"/complete_task/{task.id}"
    data = {"date": "2026-02-28"}

    first = client.post(path, data=data)
    second = client.post(path, data=data)

    assert first.status_code == 303
    assert second.status_code == 303

    assert get_user_lifetime_xp(ranking_user.id) == 25

    completions = (
        db.session.execute(db.select(TaskCompletion).where(TaskCompletion.task_id == task.id))
        .scalars()
        .all()
    )

    assert len(completions) == 1


def test_rank_thresholds_use_database_xp(ranking_user):
    add_completed_task(ranking_user.id, 600)

    xp = get_user_lifetime_xp(ranking_user.id)

    assert xp == 600
    assert calculate_rank(xp)["rank"] == "Achiever"

    add_completed_task(ranking_user.id, 400)

    xp = get_user_lifetime_xp(ranking_user.id)

    assert xp == 1000
    assert calculate_rank(xp)["rank"] == "Expert"


def test_legend_rank_works_with_database_xp(client, ranking_user):
    add_completed_task(ranking_user.id, 3500)

    xp = get_user_lifetime_xp(ranking_user.id)
    rank = calculate_rank(xp)

    assert rank["rank"] == "Legend"
    assert rank["is_max_rank"] is True
    assert rank["next_rank"] is None

    progress = client.get("/progress")

    assert progress.status_code == 200
    assert b"Legend" in progress.data
    assert b"Maximum rank" in progress.data


def test_users_have_independent_xp(ranking_user):
    other = User(
        username="otherquester",
        email="otherquester@example.com",
    )
    other.set_password("ValidPassword123!")

    db.session.add(other)
    db.session.commit()

    add_completed_task(ranking_user.id, 600)
    add_completed_task(other.id, 100)

    assert get_user_lifetime_xp(ranking_user.id) == 600
    assert get_user_lifetime_xp(other.id) == 100

    assert calculate_rank(get_user_lifetime_xp(ranking_user.id))["rank"] == "Achiever"

    assert calculate_rank(get_user_lifetime_xp(other.id))["rank"] == "Apprentice"
