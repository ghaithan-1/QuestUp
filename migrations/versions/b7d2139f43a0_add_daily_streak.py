"""Track daily streaks from timezone initialization onward.

Revision ID: b7d2139f43a0
Revises: a8e94c6d1b72
"""

import sqlalchemy as sa
from alembic import op

revision = "b7d2139f43a0"
down_revision = "a8e94c6d1b72"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("streak_timezone", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("streak_date", sa.Date(), nullable=True))
        batch_op.add_column(
            sa.Column("streak_count", sa.Integer(), nullable=False, server_default="0")
        )
        batch_op.add_column(
            sa.Column(
                "streak_completed_today", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )


def downgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("streak_completed_today")
        batch_op.drop_column("streak_count")
        batch_op.drop_column("streak_date")
        batch_op.drop_column("streak_timezone")
