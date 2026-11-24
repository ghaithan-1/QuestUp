"""Record recurring task completions by local date.

Revision ID: e43b9657a124
Revises: d6f2e7610a8c
"""

import sqlalchemy as sa
from alembic import op

revision = "e43b9657a124"
down_revision = "d6f2e7610a8c"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("task_completions") as batch_op:
        batch_op.add_column(sa.Column("occurrence_date", sa.Date(), nullable=True))
        batch_op.drop_constraint("uq_completed_task_once", type_="unique")
        batch_op.create_unique_constraint(
            "uq_task_completion_occurrence", ["task_id", "occurrence_date"]
        )


def downgrade():
    connection = op.get_bind()
    duplicate = connection.execute(
        sa.text("SELECT task_id FROM task_completions GROUP BY task_id HAVING COUNT(*) > 1 LIMIT 1")
    ).first()
    if duplicate:
        raise RuntimeError("Cannot downgrade while tasks have multiple completion records.")
    with op.batch_alter_table("task_completions") as batch_op:
        batch_op.drop_constraint("uq_task_completion_occurrence", type_="unique")
        batch_op.create_unique_constraint("uq_completed_task_once", ["task_id"])
        batch_op.drop_column("occurrence_date")
