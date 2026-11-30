from datetime import datetime, timezone

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from app import create_app
from app.extensions import db
from app.models import Badge, Task
from app.services.badges import STREAK_BADGES


@pytest.fixture
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "isolated-test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
            "WTF_CSRF_ENABLED": False,
        }
    )
    with application.app_context():
        db.create_all()
        db.session.add_all(
            Badge(code=code, milestone=milestone, name=name, description=description)
            for code, milestone, name, description in STREAK_BADGES
        )
        db.session.commit()

        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def historical_task_creation():
    """Give simulated historical tasks an appropriate creation date."""

    def set_historical_creation_date(session, flush_context, instances):
        for obj in session.new:
            if isinstance(obj, Task) and obj.created_at is None:
                obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    event.listen(Session, "before_flush", set_historical_creation_date)

    yield

    event.remove(Session, "before_flush", set_historical_creation_date)
