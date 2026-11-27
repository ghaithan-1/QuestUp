"""Seed streak badges and retain milestones visible in existing streaks.

Revision ID: c91f8a72e4b6
Revises: b7d2139f43a0
"""

import sqlalchemy as sa
from alembic import op

revision = "c91f8a72e4b6"
down_revision = "b7d2139f43a0"
branch_labels = None
depends_on = None

BADGES = (
    ("streak_3", 3, "3-day streak", "Complete quests on 3 streak days."),
    ("streak_5", 5, "5-day streak", "Complete quests on 5 streak days."),
    ("streak_10", 10, "10-day streak", "Complete quests on 10 streak days."),
    ("streak_25", 25, "25-day streak", "Complete quests on 25 streak days."),
    ("streak_100", 100, "100-day streak", "Complete quests on 100 streak days."),
)


def upgrade():
    connection = op.get_bind()
    for code, milestone, name, description in BADGES:
        existing = connection.execute(
            sa.text("SELECT milestone FROM badges WHERE code = :code"), {"code": code}
        ).scalar_one_or_none()
        if existing is not None and existing != milestone:
            raise RuntimeError(f"Existing badge {code} has an incompatible milestone.")
        if existing is None:
            connection.execute(
                sa.text(
                    "INSERT INTO badges (code, milestone, name, description) "
                    "VALUES (:code, :milestone, :name, :description)"
                ),
                {"code": code, "milestone": milestone, "name": name, "description": description},
            )
        connection.execute(
            sa.text(
                "INSERT INTO user_badges (user_id, badge_id, awarded_at) "
                "SELECT users.id, badges.id, CURRENT_TIMESTAMP FROM users "
                "JOIN badges ON badges.code = :code "
                "WHERE users.streak_count >= :milestone "
                "AND NOT EXISTS (SELECT 1 FROM user_badges "
                "WHERE user_badges.user_id = users.id AND user_badges.badge_id = badges.id)"
            ),
            {"code": code, "milestone": milestone},
        )


def downgrade():
    # Keep permanent awards and definitions if the application is rolled back.
    pass
