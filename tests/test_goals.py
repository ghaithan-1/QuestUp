from datetime import date, datetime

import pytest

from app.extensions import db
from app.models import Task, TaskCompletion, User

pytestmark = pytest.mark.usefixtures("historical_task_creation")


@pytest.fixture
def owner(client):
    user = User(username="goals", email="goals@example.com")
    user.set_password("example-password-for-testing")
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True
    return user


def task_data(**overrides):
    data = {"title": "Quest", "description": "Details", "priority": "low", "difficulty": "low"}
    data.update(overrides)
    return data


def test_create_goal_and_subtasks_and_show_goal_every_day(client, owner):
    response = client.post(
        "/create_task",
        data=task_data(title="Big goal", task_type="long", due_date="2026-03-01"),
    )
    assert response.status_code == 302
    goal = db.session.execute(db.select(Task).where(Task.title == "Big goal")).scalar_one()
    assert goal.task_type == "long"
    assert goal.deadline == datetime(2026, 3, 1)

    response = client.post(
        "/create_task",
        data=task_data(title="First step", task_type="short", parent_task_id=goal.id),
    )
    assert response.status_code == 302
    child = db.session.execute(db.select(Task).where(Task.title == "First step")).scalar_one()
    assert child.parent_task_id == goal.id
    task_page = client.get("/tasks").get_data(as_text=True)
    assert task_page.index("Big goal") < task_page.index("First step")
    assert "One-time subtasks: 0 / 1 complete" in task_page
    assert f'aria-label="Complete {child.title}"' in task_page
    for path in ("/dashboard", "/dashboard?date=2026-02-28", "/dashboard?date=2026-03-01"):
        page = client.get(path).get_data(as_text=True)
        assert "Big goal" in page
        assert "One-time subtasks: 0 / 1 complete" in page
        assert 'aria-label="Complete Big goal" disabled' in page
    assert (
        client.post("/complete_task/" + str(goal.id), data={"date": "2026-03-01"}).status_code
        == 400
    )


def test_hierarchy_rejects_invalid_parents_and_goal_recurrence(client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    goal = Task(user_id=owner.id, title="Goal", description="Details", task_type="long")
    short = Task(user_id=owner.id, title="Short", description="Details")
    foreign_goal = Task(user_id=other.id, title="Private", description="Details", task_type="long")
    db.session.add_all([goal, short, foreign_goal])
    db.session.commit()
    for overrides in (
        {"task_type": "long", "parent_task_id": goal.id},
        {"task_type": "short", "parent_task_id": short.id},
        {"task_type": "short", "parent_task_id": foreign_goal.id},
        {"task_type": "short", "parent_task_id": "invalid"},
        {"task_type": "short", "parent_task_id": "9999999999999999999999"},
        {"task_type": "invalid"},
        {"task_type": "long", "is_recurring": "on", "recurrence": "daily"},
    ):
        response = client.post("/create_task", data=task_data(**overrides))
        assert response.status_code == 400
        assert b'role="alert"' in response.data
    response = client.post(
        "/modify_task",
        data=task_data(task_id=short.id, task_type="long", parent_task_id=goal.id),
    )
    assert response.status_code == 400
    assert short.task_type == "short"
    assert short.parent_task_id is None


def test_existing_short_task_can_be_assigned_and_removed(client, owner):
    goal = Task(user_id=owner.id, title="Goal", description="Details", task_type="long")
    child = Task(user_id=owner.id, title="Step", description="Details")
    db.session.add_all([goal, child])
    db.session.commit()
    data = task_data(task_id=child.id, title="Step", parent_task_id=goal.id)
    assert client.post("/modify_task", data=data).status_code == 302
    assert child.parent_task_id == goal.id
    response = client.get("/modify_task", query_string={"task_id": child.id})
    assert f'value="{goal.id}" selected'.encode() in response.data
    data["parent_task_id"] = ""
    assert client.post("/modify_task", data=data).status_code == 302
    assert child.parent_task_id is None


def test_goal_completion_requires_finished_one_time_subtasks_and_stops_recurring(client, owner):
    goal = Task(user_id=owner.id, title="Goal", description="Details", task_type="long")
    db.session.add(goal)
    db.session.flush()
    recurring = Task(
        user_id=owner.id,
        title="Habit",
        description="Details",
        recurrence="daily",
        parent_task_id=goal.id,
    )
    db.session.add(recurring)
    db.session.flush()
    db.session.add(
        TaskCompletion(
            task_id=recurring.id,
            user_id=owner.id,
            occurrence_date=date(2026, 2, 27),
            points_awarded=20,
        )
    )
    db.session.commit()
    path = f"/complete_goal/{goal.id}"
    assert client.post(path, follow_redirects=True).status_code == 200
    assert goal.status == "pending"
    assert recurring.status == "pending"
    child = Task(user_id=owner.id, title="Step", description="Details", parent_task_id=goal.id)
    db.session.add(child)
    db.session.commit()
    response = client.post(path, follow_redirects=True)
    assert b"Complete at least one one-time subtask" in response.data
    assert goal.status == "pending"

    response = client.post(
        f"/complete_task/{child.id}",
        data={"date": "2026-02-28", "return_to": "tasks"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert child.status == "completed"
    assert b"One-time subtasks: 1 / 1 complete" in response.data
    assert f'aria-label="Complete {goal.title}" disabled'.encode() not in response.data

    assert client.post(path, follow_redirects=True).status_code == 200
    assert goal.status == "completed"
    assert recurring.status == "completed"
    assert b"Goal" not in client.get("/dashboard", query_string={"date": "2026-03-01"}).data
    assert b"Habit" not in client.get("/dashboard", query_string={"date": "2026-03-01"}).data
    assert b"Goal" in client.get("/task_archive").data
    completions = db.session.execute(db.select(TaskCompletion)).scalars().all()
    assert sorted(record.points_awarded for record in completions) == [0, 10, 20]
    assert (
        client.post(f"/complete_task/{recurring.id}", data={"date": "2026-03-01"}).status_code
        == 303
    )
    assert client.post(path).status_code == 303
    assert len(db.session.execute(db.select(TaskCompletion)).scalars().all()) == 3
    response = client.post("/create_task", data=task_data(parent_task_id=goal.id))
    assert response.status_code == 400


def test_goal_completion_requires_owner_and_login(client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    goal = Task(user_id=other.id, title="Private goal", description="Details", task_type="long")
    db.session.add(goal)
    db.session.commit()
    assert client.post(f"/complete_goal/{goal.id}").status_code == 404


def test_goal_completion_requires_login(client):
    response = client.post("/complete_goal/1")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_dashboard_shows_active_subtasks_under_their_goals(client, owner):
    first = Task(user_id=owner.id, title="First goal", description="Details", task_type="long")
    second = Task(user_id=owner.id, title="Second goal", description="Details", task_type="long")
    db.session.add_all([first, second])
    db.session.flush()
    db.session.add_all(
        [
            Task(
                user_id=owner.id, title="First step", description="Details", parent_task_id=first.id
            ),
            Task(
                user_id=owner.id,
                title="Recurring step",
                description="Details",
                parent_task_id=first.id,
                recurrence="daily",
            ),
            Task(
                user_id=owner.id,
                title="Finished step",
                description="Details",
                parent_task_id=first.id,
                status="completed",
            ),
            Task(
                user_id=owner.id,
                title="Second step",
                description="Details",
                parent_task_id=second.id,
            ),
        ]
    )
    db.session.commit()

    for path in ("/dashboard", "/dashboard?date=2026-02-28"):
        page = client.get(path).get_data(as_text=True)
        goals = page.split("<h2>Long-term quests</h2>", 1)[1].split("<h2>Today's quests</h2>", 1)[0]
        first_goal = goals.split("First goal", 1)[1].split("Second goal", 1)[0]
        assert "First step" in first_goal
        assert "Recurring step" in first_goal
        assert "Finished step" not in first_goal
        assert "Second step" in goals.split("Second goal", 1)[1]
        assert 'aria-label="Complete First step"' in first_goal


def test_complete_subtask_from_dashboard_without_due_date(client, owner):
    goal = Task(user_id=owner.id, title="Goal", description="Details", task_type="long")
    db.session.add(goal)
    db.session.flush()
    child = Task(user_id=owner.id, title="Step", description="Details", parent_task_id=goal.id)
    db.session.add(child)
    db.session.commit()
    response = client.post(
        f"/complete_task/{child.id}",
        data={"date": "2026-02-28", "return_to": "dashboard"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert response.request.path == "/dashboard"
    assert child.status == "completed"
    assert b"One-time subtasks: 1 / 1 complete" in response.data
    assert b"<strong>10</strong>" in response.data


def test_dashboard_completion_allows_standalone_but_rejects_recurring_tasks(client, owner):
    goal = Task(
        user_id=owner.id,
        title="Goal",
        description="Details",
        task_type="long",
    )

    db.session.add(goal)
    db.session.flush()

    standalone = Task(
        user_id=owner.id,
        title="Standalone",
        description="Details",
    )

    recurring = Task(
        user_id=owner.id,
        title="Habit",
        description="Details",
        parent_task_id=goal.id,
        recurrence="daily",
    )

    db.session.add_all([standalone, recurring])
    db.session.commit()

    # Standalone one-time tasks can be completed without deadlines.
    response = client.post(
        f"/complete_task/{standalone.id}",
        data={
            "date": "2026-02-28",
            "return_to": "dashboard",
        },
    )

    assert response.status_code == 303

    db.session.refresh(standalone)
    assert standalone.status == "completed"

    # Recurring tasks must still use their scheduled completion flow.
    response = client.post(
        f"/complete_task/{recurring.id}",
        data={
            "date": "2026-02-28",
            "return_to": "dashboard",
        },
    )

    assert response.status_code == 400

    db.session.refresh(recurring)
    assert recurring.status == "pending"


def test_delete_goal_removes_all_subtasks_but_preserves_xp(client, owner):
    goal = Task(user_id=owner.id, title="Delete goal", description="Details", task_type="long")
    db.session.add(goal)
    db.session.flush()
    done = Task(
        user_id=owner.id,
        title="Done step",
        description="Details",
        parent_task_id=goal.id,
        status="completed",
    )
    recurring = Task(
        user_id=owner.id,
        title="Daily step",
        description="Details",
        parent_task_id=goal.id,
        recurrence="daily",
    )
    db.session.add_all([done, recurring])
    db.session.flush()
    db.session.add_all(
        [
            TaskCompletion(task_id=done.id, user_id=owner.id, points_awarded=20),
            TaskCompletion(
                task_id=recurring.id,
                user_id=owner.id,
                points_awarded=30,
                occurrence_date=date(2026, 2, 28),
            ),
        ]
    )
    db.session.commit()

    edit = client.get("/modify_task", query_string={"task_id": goal.id})
    assert f'href="/confirm_delete_task/{goal.id}"'.encode() in edit.data
    confirm = client.get(f"/confirm_delete_task/{goal.id}")
    assert b"all of its subtasks" in confirm.data
    assert b"Previously earned XP will be kept" in confirm.data
    assert not goal.is_deleted
    assert client.post(f"/delete_task/{goal.id}").status_code == 303
    assert all(task.is_deleted for task in (goal, done, recurring))
    for path in ("/tasks", "/dashboard?date=2026-03-01", "/task_archive"):
        page = client.get(path).data
        assert all(title not in page for title in (b"Delete goal", b"Done step", b"Daily step"))
    assert b"<strong>50</strong>" in client.get("/dashboard").data
    assert len(db.session.execute(db.select(TaskCompletion)).scalars().all()) == 2
    for task in (goal, done, recurring):
        assert client.get("/modify_task", query_string={"task_id": task.id}).status_code == 404
        assert client.post("/modify_task", data=task_data(task_id=task.id)).status_code == 404
        assert client.post(f"/delete_task/{task.id}").status_code == 404
    assert client.post(f"/complete_goal/{goal.id}").status_code == 404
    assert (
        client.post(f"/complete_task/{recurring.id}", data={"date": "2026-03-01"}).status_code
        == 404
    )
    assert client.post("/create_task", data=task_data(parent_task_id=goal.id)).status_code == 400


def test_deleting_subtask_updates_goal_progress_and_keeps_earned_xp(client, owner):
    goal = Task(user_id=owner.id, title="Goal", description="Details", task_type="long")
    db.session.add(goal)
    db.session.flush()
    completed = Task(
        user_id=owner.id,
        title="Finished step",
        description="Details",
        parent_task_id=goal.id,
        status="completed",
    )
    pending = Task(
        user_id=owner.id, title="Pending step", description="Details", parent_task_id=goal.id
    )
    db.session.add_all([completed, pending])
    db.session.flush()
    db.session.add(TaskCompletion(task_id=completed.id, user_id=owner.id, points_awarded=10))
    db.session.commit()

    assert client.post(f"/delete_task/{pending.id}").status_code == 303
    assert b"One-time subtasks: 1 / 1 complete" in client.get("/tasks").data
    assert client.post(f"/complete_goal/{goal.id}").status_code == 303
    assert goal.status == "completed"
    assert client.post(f"/delete_task/{completed.id}").status_code == 303
    assert b"Finished step" not in client.get("/task_archive").data
    assert b"<strong>10</strong>" in client.get("/dashboard").data


def test_deleted_completed_subtask_does_not_allow_goal_completion(client, owner):
    goal = Task(user_id=owner.id, title="Goal", description="Details", task_type="long")
    db.session.add(goal)
    db.session.flush()
    child = Task(
        user_id=owner.id,
        title="Completed step",
        description="Details",
        parent_task_id=goal.id,
        status="completed",
    )
    db.session.add(child)
    db.session.commit()
    assert client.post(f"/delete_task/{child.id}").status_code == 303
    assert b"One-time subtasks: 0 / 0 complete" in client.get("/tasks").data
    assert client.post(f"/complete_goal/{goal.id}").status_code == 303
    assert goal.status == "pending"


def test_delete_requires_ownership_and_post(client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    private = Task(user_id=other.id, title="Private", description="Details")
    db.session.add(private)
    db.session.commit()
    assert client.get(f"/delete_task/{private.id}").status_code == 405
    assert client.get(f"/confirm_delete_task/{private.id}").status_code == 404
    assert client.post(f"/delete_task/{private.id}").status_code == 404
    assert client.post("/delete_task/999999").status_code == 404
    assert not private.is_deleted


def test_delete_requires_login(client):
    for response in (client.get("/confirm_delete_task/1"), client.post("/delete_task/1")):
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]
