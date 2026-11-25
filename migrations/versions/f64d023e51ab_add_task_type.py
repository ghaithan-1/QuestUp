"""Distinguish short-term tasks from long-term tasks.

Revision ID: f64d023e51ab
Revises: e43b9657a124
"""

import sqlalchemy as sa
from alembic import op

revision = "f64d023e51ab"
down_revision = "e43b9657a124"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    invalid = connection.execute(
        sa.text(
            "SELECT child.id FROM tasks child "
            "LEFT JOIN tasks parent ON parent.id = child.parent_task_id "
            "WHERE child.parent_task_id IS NOT NULL AND "
            "(parent.id IS NULL OR parent.parent_task_id IS NOT NULL "
            "OR parent.user_id != child.user_id OR parent.recurrence != 'none') LIMIT 1"
        )
    ).first()
    if invalid:
        raise RuntimeError("Existing task links must have same-owner, non-recurring root parents.")

    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(
            sa.Column("task_type", sa.String(5), nullable=False, server_default="short")
        )
    connection.execute(
        sa.text(
            "UPDATE tasks SET task_type = 'long' "
            "WHERE id IN (SELECT parent_task_id FROM tasks WHERE parent_task_id IS NOT NULL)"
        )
    )
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.create_check_constraint("ck_task_type", "task_type IN ('short','long')")
        batch_op.create_check_constraint(
            "ck_long_task_no_parent", "task_type = 'short' OR parent_task_id IS NULL"
        )


def downgrade():
    if (
        op.get_bind()
        .execute(sa.text("SELECT id FROM tasks WHERE task_type = 'long' LIMIT 1"))
        .first()
    ):
        raise RuntimeError("Cannot downgrade while long-term tasks exist.")
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_constraint("ck_long_task_no_parent", type_="check")
        batch_op.drop_constraint("ck_task_type", type_="check")
        batch_op.drop_column("task_type")
