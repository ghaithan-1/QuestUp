import re
from datetime import datetime

import pytest

from app.extensions import db
from app.models import Group, GroupMember, Task, TaskCompletion, User


@pytest.fixture
def owner(client):
    user = User(username="groupowner", email="groupowner@example.com")
    user.set_password("example-password-for-testing")
    db.session.add(user)
    db.session.commit()
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True
    return user


def test_group_creation_with_csrf_saves_owner_and_shows_group(app, client, owner):
    app.config["WTF_CSRF_ENABLED"] = True
    page = client.get("/group_creation").get_data(as_text=True)
    form = re.search(r'<form method="post" action="/create_group">(.*?)</form>', page, re.S)
    assert form is not None
    token = re.search(r'name="csrf_token"\s+value="([^"]+)"', form.group(1))
    assert token is not None

    response = client.post(
        "/create_group", data={"group_name": "Study group", "csrf_token": token.group(1)}
    )
    assert response.status_code == 302
    group = db.session.execute(db.select(Group).where(Group.name == "Study group")).scalar_one()
    assert group.owner_id == owner.id
    assert group.invite_code
    assert db.session.execute(
        db.select(GroupMember).where(
            GroupMember.group_id == group.id, GroupMember.user_id == owner.id
        )
    ).scalar_one()
    detail = client.get(response.headers["Location"])
    assert detail.status_code == 200
    assert b"Study group" in detail.data
    assert group.invite_code.encode() in detail.data
    assert b"Study group" in client.get("/groups").data


def test_group_creation_rejects_missing_csrf(app, client, owner):
    app.config["WTF_CSRF_ENABLED"] = True
    response = client.post("/create_group", data={"group_name": "Study group"})
    assert response.status_code == 400
    assert b"The CSRF token is missing" in response.data
    assert db.session.execute(db.select(Group)).scalars().all() == []


@pytest.mark.parametrize("name", ["", "   ", "a" * 101])
def test_group_creation_rejects_invalid_name(client, owner, name):
    response = client.post("/create_group", data={"group_name": name})
    assert response.status_code == 400
    assert b"Enter a group name" in response.data
    assert db.session.execute(db.select(Group)).scalars().all() == []


def test_group_details_require_membership(client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    group = Group(owner_id=other.id, name="Other secret guild", invite_code="private-code")
    db.session.add(group)
    db.session.commit()
    assert client.get(f"/group/{group.id}").status_code == 404
    assert b"Other secret guild" not in client.get("/groups").data


def test_group_member_cannot_see_owner_invite_code(client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    group = Group(owner_id=other.id, name="Shared", invite_code="private-code")
    db.session.add(group)
    db.session.flush()
    db.session.add(GroupMember(group_id=group.id, user_id=owner.id))
    db.session.commit()
    response = client.get(f"/group/{group.id}")
    assert response.status_code == 200
    assert b"Shared" in response.data
    assert b"private-code" not in response.data


def test_member_can_leave_group_with_csrf(app, client, owner):
    other = User(username="other", email="other@example.com")
    other.set_password("example-password-for-testing")
    db.session.add(other)
    db.session.flush()
    group = Group(owner_id=other.id, name="Shared", invite_code="private-code")
    db.session.add(group)
    db.session.flush()
    db.session.add_all(
        [
            GroupMember(group_id=group.id, user_id=owner.id),
            GroupMember(group_id=group.id, user_id=other.id),
        ]
    )
    db.session.commit()
    app.config["WTF_CSRF_ENABLED"] = True
    html = client.get(f"/group/{group.id}").get_data(as_text=True)
    form = re.search(r'<form method="post" action="/leave_group">(.*?)</form>', html, re.S)
    assert form is not None
    assert 'type="submit" class="btn btn-outline">Leave Group' in form.group(1)
    token = re.search(r'name="csrf_token"\s+value="([^"]+)"', form.group(1))
    assert token is not None
    assert client.post("/leave_group", data={"group_id": group.id}).status_code == 400
    response = client.post(
        "/leave_group", data={"group_id": group.id, "csrf_token": token.group(1)}
    )
    assert response.status_code == 302
    assert (
        db.session.execute(
            db.select(GroupMember).where(
                GroupMember.group_id == group.id, GroupMember.user_id == owner.id
            )
        ).scalar_one_or_none()
        is None
    )
    assert (
        db.session.execute(
            db.select(GroupMember).where(
                GroupMember.group_id == group.id, GroupMember.user_id == other.id
            )
        ).scalar_one_or_none()
        is not None
    )
    assert client.get(f"/group/{group.id}").status_code == 404
    assert b"Shared" not in client.get("/groups").data


def test_owner_cannot_leave_group_even_with_direct_post(client, owner):
    group = Group(owner_id=owner.id, name="Owned", invite_code="owner-code")
    db.session.add(group)
    db.session.flush()
    db.session.add(GroupMember(group_id=group.id, user_id=owner.id))
    db.session.commit()
    page = client.get(f"/group/{group.id}").get_data(as_text=True)
    assert 'class="btn btn-outline" disabled>Leave Group' in page
    assert "Owners cannot leave their group." in page
    response = client.post("/leave_group", data={"group_id": group.id}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Owners cannot leave their group." in response.data
    assert (
        db.session.execute(
            db.select(GroupMember).where(
                GroupMember.group_id == group.id, GroupMember.user_id == owner.id
            )
        ).scalar_one_or_none()
        is not None
    )


def test_group_leaderboard_shows_members_lifetime_xp_in_order(client, owner):
    alice = User(username="alice", email="alice@example.com", password_hash="hash")
    bob = User(username="bob", email="bob@example.com", password_hash="hash")
    zoe = User(username="zoe", email="zoe@example.com", password_hash="hash")
    outsider = User(username="outsider", email="outsider@example.com", password_hash="hash")
    db.session.add_all([alice, bob, zoe, outsider])
    db.session.flush()
    group = Group(owner_id=owner.id, name="Team", invite_code="team-code")
    other_group = Group(owner_id=alice.id, name="Another", invite_code="another-code")
    db.session.add_all([group, other_group])
    db.session.flush()
    db.session.add_all(
        [
            GroupMember(group_id=group.id, user_id=user.id, joined_at=datetime(2026, 3, 1))
            for user in (owner, alice, bob, zoe)
        ]
        + [GroupMember(group_id=other_group.id, user_id=alice.id)]
    )
    for user, points in ((alice, (40, 20)), (bob, (60,)), (zoe, (80,)), (outsider, (1000,))):
        task = Task(user_id=user.id, title="Private task", description="Details", is_deleted=True)
        db.session.add(task)
        db.session.flush()
        db.session.add_all(
            TaskCompletion(
                task_id=task.id,
                user_id=user.id,
                points_awarded=value,
                completed_at=datetime(2026, 1, 1),
            )
            for value in points
        )
    db.session.commit()

    page = client.get(f"/group/{group.id}").get_data(as_text=True)
    leaderboard = re.search(r'<ol class="group-leaderboard">(.*?)</ol>', page, re.S)
    assert leaderboard is not None
    entries = re.findall(r"<li\b[^>]*>(.*?)</li>", leaderboard.group(1), re.S)
    assert len(entries) == 4
    for entry, name, xp in zip(
        entries, ("zoe", "alice", "bob", "groupowner"), (80, 60, 60, 0), strict=True
    ):
        assert name in entry
        assert f"{xp} XP" in entry
    assert "outsider" not in page
    assert "Private task" not in page
