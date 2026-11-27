from app import create_app
from app.extensions import db
from app.models import Badge, User, UserBadge


def test_badge_migration_backfills_current_streaks_and_preserves_awards(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "isolated-test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'migration.db'}",
        }
    )
    runner = application.test_cli_runner()
    result = runner.invoke(args=["db", "upgrade", "b7d2139f43a0"])
    assert result.exit_code == 0, result.output

    with application.app_context():
        db.session.add_all(
            [
                User(
                    username="longstreak",
                    email="long@example.com",
                    password_hash="hash",
                    streak_count=25,
                ),
                User(
                    username="shortstreak",
                    email="short@example.com",
                    password_hash="hash",
                    streak_count=2,
                ),
            ]
        )
        db.session.commit()

    result = runner.invoke(args=["db", "upgrade"])
    assert result.exit_code == 0, result.output
    with application.app_context():
        awards = db.session.execute(
            db.select(User.username, Badge.milestone)
            .join(UserBadge, UserBadge.user_id == User.id)
            .join(Badge, Badge.id == UserBadge.badge_id)
            .order_by(Badge.milestone)
        ).all()
        assert awards == [
            ("longstreak", 3),
            ("longstreak", 5),
            ("longstreak", 10),
            ("longstreak", 25),
        ]

    result = runner.invoke(args=["db", "downgrade", "b7d2139f43a0"])
    assert result.exit_code == 0, result.output
    result = runner.invoke(args=["db", "upgrade"])
    assert result.exit_code == 0, result.output
    with application.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(UserBadge)) == 4
