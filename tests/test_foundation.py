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
