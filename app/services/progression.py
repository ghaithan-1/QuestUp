"""Database queries for user XP progression."""

from app.extensions import db
from app.models import TaskCompletion


def get_user_lifetime_xp(user_id: int) -> int:
    """Return total XP earned from a user's task completions."""

    total = db.session.scalar(
        db.select(
            db.func.coalesce(
                db.func.sum(TaskCompletion.points_awarded),
                0,
            )
        ).where(TaskCompletion.user_id == user_id)
    )

    return int(total)
