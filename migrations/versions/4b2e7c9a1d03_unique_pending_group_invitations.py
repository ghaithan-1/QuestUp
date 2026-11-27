"""Prevent duplicate pending group invitations.

Revision ID: 4b2e7c9a1d03
Revises: c91f8a72e4b6
"""

import sqlalchemy as sa
from alembic import op

revision = "4b2e7c9a1d03"
down_revision = "c91f8a72e4b6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "uq_pending_group_invitation",
        "group_invitations",
        ["group_id", "invited_user_id"],
        unique=True,
        sqlite_where=sa.text("status = 'pending'"),
    )


def downgrade():
    op.drop_index(
        "uq_pending_group_invitation",
        table_name="group_invitations",
    )
