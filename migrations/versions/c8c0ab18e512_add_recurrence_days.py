"""Store selected weekdays for weekly recurrence.

Revision ID: c8c0ab18e512
Revises: ed346f6edb49
"""

import sqlalchemy as sa
from alembic import op

revision = "c8c0ab18e512"
down_revision = "ed346f6edb49"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(sa.Column("recurrence_days", sa.String(length=27), nullable=True))


def downgrade():
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_column("recurrence_days")
