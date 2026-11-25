"""Keep completion history when tasks are deleted.

Revision ID: a8e94c6d1b72
Revises: f64d023e51ab
"""

import sqlalchemy as sa
from alembic import op

revision = "a8e94c6d1b72"
down_revision = "f64d023e51ab"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(
            sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade():
    if (
        op.get_bind()
        .execute(sa.text("SELECT id FROM tasks WHERE is_deleted = true LIMIT 1"))
        .first()
    ):
        raise RuntimeError("Cannot downgrade while deleted tasks exist.")
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_column("is_deleted")
