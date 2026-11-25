"""Store the start date for weekly and monthly tasks.

Revision ID: d6f2e7610a8c
Revises: c8c0ab18e512
"""

import sqlalchemy as sa
from alembic import op

revision = "d6f2e7610a8c"
down_revision = "c8c0ab18e512"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(sa.Column("recurrence_start", sa.Date(), nullable=True))


def downgrade():
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_column("recurrence_start")
