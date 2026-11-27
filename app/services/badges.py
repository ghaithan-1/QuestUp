"""Permanent streak milestone badges."""

from sqlalchemy import and_

from app.extensions import db
from app.models import Badge, UserBadge

STREAK_BADGES = (
    ("streak_3", 3, "3-day streak", "Complete quests on 3 streak days."),
    ("streak_5", 5, "5-day streak", "Complete quests on 5 streak days."),
    ("streak_10", 10, "10-day streak", "Complete quests on 10 streak days."),
    ("streak_25", 25, "25-day streak", "Complete quests on 25 streak days."),
    ("streak_100", 100, "100-day streak", "Complete quests on 100 streak days."),
)


def get_streak_badges(user_id):
    codes = {code: milestone for code, milestone, _, _ in STREAK_BADGES}
    rows = db.session.execute(
        db.select(Badge, UserBadge)
        .outerjoin(
            UserBadge,
            and_(UserBadge.badge_id == Badge.id, UserBadge.user_id == user_id),
        )
        .where(Badge.code.in_(codes))
        .order_by(Badge.milestone)
    ).all()
    if {badge.code: badge.milestone for badge, _ in rows} != codes:
        raise RuntimeError(
            "Streak badge definitions are missing or invalid; run database migrations."
        )
    return rows


def award_streak_badges(user):
    if user.streak_count < STREAK_BADGES[0][1]:
        return
    with db.session.no_autoflush:
        badges = get_streak_badges(user.id)
        for badge, award in badges:
            if award is None and user.streak_count >= badge.milestone:
                db.session.add(UserBadge(user_id=user.id, badge_id=badge.id))
