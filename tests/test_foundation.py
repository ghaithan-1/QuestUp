import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Group, GroupMember, Task, User


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok", "application": "QuestUp"}


def test_all_foundation_pages_load(client):
    for path in ("/", "/dashboard", "/tasks", "/progress", "/groups", "/login", "/register"):
        response = client.get(path)
        assert response.status_code == 200
        assert b"QuestUp" in response.data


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
