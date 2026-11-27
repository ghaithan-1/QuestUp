"""Integration tests for direct group invitations."""

import re

import pytest
from flask import g
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Group, GroupInvitation, GroupMember, User


@pytest.fixture
def invitation_setup(client):
    """Create an owner, recipient, outsider, and private group."""

    owner = User(username="inviteowner", email="inviteowner@example.com")
    owner.set_password("ValidPassword123!")

    recipient = User(username="inviterecipient", email="recipient@example.com")
    recipient.set_password("ValidPassword123!")

    outsider = User(username="inviteoutsider", email="outsider@example.com")
    outsider.set_password("ValidPassword123!")

    db.session.add_all([owner, recipient, outsider])
    db.session.flush()

    group = Group(
        owner_id=owner.id,
        name="Invitation Test Group",
        invite_code="test-invitation-code",
    )

    db.session.add(group)
    db.session.flush()

    db.session.add(
        GroupMember(
            group_id=group.id,
            user_id=owner.id,
        )
    )

    db.session.commit()

    def login_as(user):
        with client.session_transaction() as session:
            session["_user_id"] = str(user.id)
            session["_fresh"] = True

        # Clear Flask-Login's cached user after switching test accounts.
        g.pop("_login_user", None)

    login_as(owner)

    return owner, recipient, outsider, group, login_as


def send_invitation(client, group, username):
    return client.post(
        "/send_group_invitation",
        data={
            "group_id": group.id,
            "username": username,
        },
    )


def get_invitation(group_id, user_id):
    return db.session.execute(
        db.select(GroupInvitation).where(
            GroupInvitation.group_id == group_id,
            GroupInvitation.invited_user_id == user_id,
        )
    ).scalar_one_or_none()


def test_owner_can_send_invitation(client, invitation_setup):
    owner, recipient, _, group, _ = invitation_setup

    response = send_invitation(client, group, recipient.username)

    assert response.status_code == 303

    invitation = get_invitation(group.id, recipient.id)

    assert invitation is not None
    assert invitation.status == "pending"
    assert invitation.invited_by_user_id == owner.id


def test_nonowner_cannot_send_invitation(client, invitation_setup):
    _, recipient, outsider, group, login_as = invitation_setup

    login_as(outsider)

    response = send_invitation(client, group, recipient.username)

    assert response.status_code == 404
    assert get_invitation(group.id, recipient.id) is None


def test_duplicate_pending_invitation_prevented(client, invitation_setup):
    _, recipient, _, group, _ = invitation_setup

    send_invitation(client, group, recipient.username)
    send_invitation(client, group, recipient.username)

    invitations = (
        db.session.execute(
            db.select(GroupInvitation).where(
                GroupInvitation.group_id == group.id,
                GroupInvitation.invited_user_id == recipient.id,
                GroupInvitation.status == "pending",
            )
        )
        .scalars()
        .all()
    )

    assert len(invitations) == 1


def test_recipient_can_accept_invitation(client, invitation_setup):
    _, recipient, _, group, login_as = invitation_setup

    send_invitation(client, group, recipient.username)

    invitation = get_invitation(group.id, recipient.id)

    login_as(recipient)
    pending_page = client.get("/group_invitations")

    assert pending_page.status_code == 200
    assert b"Invitation Test Group" in pending_page.data

    response = client.post(
        "/respond_group_invitation",
        data={
            "invitation_id": invitation.id,
            "action": "accept",
        },
    )

    assert response.status_code == 303

    db.session.refresh(invitation)

    assert invitation.status == "accepted"

    membership = db.session.execute(
        db.select(GroupMember).where(
            GroupMember.group_id == group.id,
            GroupMember.user_id == recipient.id,
        )
    ).scalar_one_or_none()

    assert membership is not None


def test_recipient_can_decline_invitation(client, invitation_setup):
    _, recipient, _, group, login_as = invitation_setup

    send_invitation(client, group, recipient.username)

    invitation = get_invitation(group.id, recipient.id)

    login_as(recipient)

    response = client.post(
        "/respond_group_invitation",
        data={
            "invitation_id": invitation.id,
            "action": "decline",
        },
    )

    assert response.status_code == 303

    db.session.refresh(invitation)

    assert invitation.status == "declined"

    membership = db.session.execute(
        db.select(GroupMember).where(
            GroupMember.group_id == group.id,
            GroupMember.user_id == recipient.id,
        )
    ).scalar_one_or_none()

    assert membership is None


def test_outsider_cannot_accept_invitation(client, invitation_setup):
    _, recipient, outsider, group, login_as = invitation_setup

    send_invitation(client, group, recipient.username)

    invitation = get_invitation(group.id, recipient.id)

    login_as(outsider)

    response = client.post(
        "/respond_group_invitation",
        data={
            "invitation_id": invitation.id,
            "action": "accept",
        },
    )

    assert response.status_code == 404

    db.session.refresh(invitation)

    assert invitation.status == "pending"


def test_invitation_cannot_be_accepted_twice(client, invitation_setup):
    _, recipient, _, group, login_as = invitation_setup

    send_invitation(client, group, recipient.username)

    invitation = get_invitation(group.id, recipient.id)

    login_as(recipient)

    data = {
        "invitation_id": invitation.id,
        "action": "accept",
    }

    first_response = client.post(
        "/respond_group_invitation",
        data=data,
    )

    second_response = client.post(
        "/respond_group_invitation",
        data=data,
    )

    assert first_response.status_code == 303
    assert second_response.status_code == 404

    memberships = (
        db.session.execute(
            db.select(GroupMember).where(
                GroupMember.group_id == group.id,
                GroupMember.user_id == recipient.id,
            )
        )
        .scalars()
        .all()
    )

    assert len(memberships) == 1


def test_invitation_response_requires_csrf(client, app, invitation_setup):
    _, recipient, _, group, login_as = invitation_setup

    send_invitation(client, group, recipient.username)

    invitation = get_invitation(group.id, recipient.id)

    login_as(recipient)

    app.config["WTF_CSRF_ENABLED"] = True

    response = client.post(
        "/respond_group_invitation",
        data={
            "invitation_id": invitation.id,
            "action": "accept",
        },
    )

    assert response.status_code == 400

    db.session.refresh(invitation)
    assert invitation.status == "pending"

    page = client.get("/group_invitations").get_data(as_text=True)

    assert re.search(
        r'name="csrf_token"\s+value="[^"]+"',
        page,
    )


def test_database_rejects_duplicate_pending_invitations(app):
    from app.models import Group, User

    owner = User(
        username="duplicate_owner",
        email="duplicate_owner@example.com",
    )
    owner.set_password("SecurePassword123!")

    recipient = User(
        username="duplicate_recipient",
        email="duplicate_recipient@example.com",
    )
    recipient.set_password("SecurePassword123!")

    db.session.add_all([owner, recipient])
    db.session.flush()

    group = Group(
        owner_id=owner.id,
        name="Duplicate Protection Group",
        invite_code="DUPLICATE_TEST",
    )

    db.session.add(group)
    db.session.flush()

    first_invitation = GroupInvitation(
        group_id=group.id,
        invited_user_id=recipient.id,
        invited_by_user_id=owner.id,
        status="pending",
    )

    db.session.add(first_invitation)
    db.session.commit()

    second_invitation = GroupInvitation(
        group_id=group.id,
        invited_user_id=recipient.id,
        invited_by_user_id=owner.id,
        status="pending",
    )

    db.session.add(second_invitation)

    with pytest.raises(IntegrityError):
        db.session.commit()

    db.session.rollback()
