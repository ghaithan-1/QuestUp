from datetime import date, datetime, timezone

import pytest

from app.extensions import db
from app.models import Badge, Task, TaskCompletion, User, UserBadge
from app.services import streaks

pytestmark = pytest.mark.usefixtures("historical_task_creation")


@pytest.fixture
def setup_streak(client, monkeypatch):
    user = User(username="streakuser", email="streak@example.com")
    user.set_password("example-password-for-testing")
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True
    clock = [date(2026, 3, 1)]
    monkeypatch.setattr(streaks, "local_today", lambda user: clock[0])
    assert client.post("/streak_timezone", json={"timezone": "America/New_York"}).status_code == 200
    return user, clock


def create_task(client, **values):
    data = {"title": "Quest", "description": "Details", "priority": "low", "difficulty": "low"}
    data.update(values)
    assert client.post("/create_task", data=data).status_code == 302
    return db.session.execute(db.select(Task).where(Task.title == data["title"])).scalar_one()


def test_streak_counts_once_per_completed_day_and_survives_break_days(client, setup_streak):
    user, clock = setup_streak
    first = create_task(client, title="First", due_date="2026-03-01")
    second = create_task(client, title="Second", due_date="2026-03-01")
    assert b"Complete a task by midnight" in client.get("/dashboard").data
    for task in (first, second):
        assert (
            client.post(f"/complete_task/{task.id}", data={"date": "2026-03-01"}).status_code == 303
        )
    assert user.streak_count == 1
    assert b"data-streak-count>1</strong>" in client.get("/dashboard").data
    assert b"Safe today" in client.get("/dashboard").data

    clock[0] = date(2026, 3, 4)
    client.get("/dashboard")
    assert user.streak_count == 1
    assert b"Break day" in client.get("/dashboard").data
    third = create_task(client, title="Third", due_date="2026-03-04")
    assert client.post(f"/complete_task/{third.id}", data={"date": "2026-03-04"}).status_code == 303
    assert user.streak_count == 2


def test_scheduled_day_breaks_at_midnight_not_when_created(client, setup_streak):
    user, clock = setup_streak
    first = create_task(client, title="First", due_date="2026-03-01")
    client.post(f"/complete_task/{first.id}", data={"date": "2026-03-01"})
    clock[0] = date(2026, 3, 2)
    create_task(client, title="Missed", due_date="2026-03-02")
    assert user.streak_count == 1
    clock[0] = date(2026, 3, 3)
    client.get("/dashboard")
    assert user.streak_count == 0


@pytest.mark.parametrize("action", ["delete", "reschedule"])
def test_removing_last_task_makes_break_day(client, setup_streak, action):
    user, clock = setup_streak
    first = create_task(client, title="First", due_date="2026-03-01")
    client.post(f"/complete_task/{first.id}", data={"date": "2026-03-01"})
    clock[0] = date(2026, 3, 2)
    task = create_task(client, title="Remove", due_date="2026-03-02")
    if action == "delete":
        assert client.post(f"/delete_task/{task.id}").status_code == 303
    else:
        assert (
            client.post(
                "/modify_task",
                data={
                    "task_id": task.id,
                    "title": task.title,
                    "description": "Details",
                    "priority": "low",
                    "difficulty": "low",
                    "due_date": "2026-03-05",
                },
            ).status_code
            == 302
        )
    clock[0] = date(2026, 3, 3)
    client.get("/dashboard")
    assert user.streak_count == 1


def test_deleting_one_of_multiple_tasks_does_not_make_break_day(client, setup_streak):
    user, clock = setup_streak
    first = create_task(client, title="First", due_date="2026-03-01")
    client.post(f"/complete_task/{first.id}", data={"date": "2026-03-01"})
    clock[0] = date(2026, 3, 2)
    removed = create_task(client, title="Remove", due_date="2026-03-02")
    create_task(client, title="Keep", due_date="2026-03-02")
    client.post(f"/delete_task/{removed.id}")
    clock[0] = date(2026, 3, 3)
    client.get("/dashboard")
    assert user.streak_count == 0


def test_completed_day_keeps_credit_after_task_deletion(client, setup_streak):
    user, clock = setup_streak
    task = create_task(client, due_date="2026-03-01")
    client.post(f"/complete_task/{task.id}", data={"date": "2026-03-01"})
    client.post(f"/delete_task/{task.id}")
    clock[0] = date(2026, 3, 2)
    client.get("/dashboard")
    assert user.streak_count == 1


def test_missed_recurring_day_is_reconciled_before_deletion(client, setup_streak):
    user, clock = setup_streak
    task = create_task(client, is_recurring="on", recurrence="daily")
    client.post(f"/complete_task/{task.id}", data={"date": "2026-03-01"})
    clock[0] = date(2026, 3, 3)
    client.post(f"/delete_task/{task.id}")
    assert user.streak_count == 0


def test_scheduled_long_term_goal_counts_as_an_assigned_task(client, setup_streak):
    user, clock = setup_streak
    first = create_task(client, title="First", due_date="2026-03-01")
    client.post(f"/complete_task/{first.id}", data={"date": "2026-03-01"})
    clock[0] = date(2026, 3, 2)
    create_task(client, title="Goal", task_type="long", due_date="2026-03-02")
    clock[0] = date(2026, 3, 3)
    client.get("/dashboard")
    assert user.streak_count == 0


def test_timezone_initialization_is_validated_and_does_not_rebuild_history(client, monkeypatch):
    user = User(username="newuser", email="new@example.com")
    user.set_password("example-password-for-testing")
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True
    monkeypatch.setattr(streaks, "local_today", lambda user: date(2026, 3, 1))
    assert client.post("/streak_timezone", json={"timezone": "../bad"}).status_code == 400
    response = client.post("/streak_timezone", json={"timezone": "America/New_York"})
    assert response.json == {
        "timezone": "America/New_York",
        "count": 0,
        "status": "Break day",
    }
    assert user.streak_date == date(2026, 3, 1)
    response = client.post("/streak_timezone", json={"timezone": "UTC"})
    assert response.json["timezone"] == "America/New_York"


def test_local_day_uses_saved_timezone(monkeypatch):
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 3, 2, 4, 30, tzinfo=timezone.utc)

    monkeypatch.setattr(streaks, "datetime", FixedDatetime)
    user = User(streak_timezone="America/New_York")
    assert streaks.local_today(user) == date(2026, 3, 1)


@pytest.mark.parametrize("milestone", [3, 5, 10, 25, 100])
def test_streak_milestones_award_each_eligible_badge_once(client, setup_streak, milestone):
    user, _ = setup_streak
    user.streak_count = milestone - 1
    db.session.commit()
    task = create_task(client, is_recurring="on", recurrence="daily")
    for _ in range(2):
        assert (
            client.post(f"/complete_task/{task.id}", data={"date": "2026-03-01"}).status_code == 303
        )
    awards = (
        db.session.execute(
            db.select(Badge.milestone)
            .join(UserBadge, UserBadge.badge_id == Badge.id)
            .where(UserBadge.user_id == user.id)
            .order_by(Badge.milestone)
        )
        .scalars()
        .all()
    )
    assert awards == [level for level in (3, 5, 10, 25, 100) if level <= milestone]


def test_badges_remain_earned_after_streak_reset_and_are_private(client, setup_streak):
    user, clock = setup_streak
    task = create_task(client, is_recurring="on", recurrence="daily")
    for day in (1, 2, 3):
        clock[0] = date(2026, 3, day)
        assert (
            client.post(
                f"/complete_task/{task.id}", data={"date": clock[0].isoformat()}
            ).status_code
            == 303
        )
    clock[0] = date(2026, 3, 5)
    client.get("/dashboard")
    assert user.streak_count == 0
    page = client.get("/progress").get_data(as_text=True)
    assert "3-day streak" in page
    assert page.count(">Earned</span>") == 1
    assert page.count(">Locked</span>") == 4
    assert (
        db.session.scalar(
            db.select(db.func.count()).select_from(UserBadge).where(UserBadge.user_id == user.id)
        )
        == 1
    )

    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.commit()
    assert client.post("/logout").status_code == 302
    assert (
        client.post(
            "/login", data={"email": other.email, "password": "example-password-for-testing"}
        ).status_code
        == 302
    )
    other_page = client.get("/progress").get_data(as_text=True)
    assert ">Earned</span>" not in other_page
    assert other_page.count(">Locked</span>") == 5


def test_duplicate_recurring_completion_does_not_award_badge(client, setup_streak):
    user, clock = setup_streak
    task = create_task(client, is_recurring="on", recurrence="daily")
    user.streak_count = 2
    db.session.add(
        TaskCompletion(
            user_id=user.id,
            task_id=task.id,
            occurrence_date=clock[0],
            points_awarded=10,
        )
    )
    db.session.commit()
    assert client.post(f"/complete_task/{task.id}", data={"date": "2026-03-01"}).status_code == 303
    db.session.refresh(user)
    assert user.streak_count == 2
    assert db.session.scalar(db.select(db.func.count()).select_from(UserBadge)) == 0


def test_historical_completion_does_not_increase_current_streak(client, setup_streak):
    user, clock = setup_streak

    clock[0] = date(2026, 3, 5)

    task = create_task(
        client,
        title="Historical quest",
        due_date="2026-03-01",
    )

    response = client.post(
        f"/complete_task/{task.id}",
        data={"date": "2026-03-01"},
    )

    assert response.status_code == 303

    db.session.refresh(user)

    assert user.streak_count == 0
    assert user.streak_completed_today is False

    completion = db.session.execute(
        db.select(TaskCompletion).where(TaskCompletion.task_id == task.id)
    ).scalar_one()

    assert completion.points_awarded == 10


def test_future_completion_is_rejected(client, setup_streak):
    user, clock = setup_streak

    clock[0] = date(2026, 3, 5)

    task = create_task(
        client,
        title="Future recurring quest",
        is_recurring="on",
        recurrence="daily",
    )

    response = client.post(
        f"/complete_task/{task.id}",
        data={"date": "2026-03-06"},
    )

    assert response.status_code == 400

    db.session.refresh(user)

    assert user.streak_count == 0

    completions = (
        db.session.execute(db.select(TaskCompletion).where(TaskCompletion.task_id == task.id))
        .scalars()
        .all()
    )

    assert completions == []
