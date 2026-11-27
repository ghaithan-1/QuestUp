import pytest

from app import create_app
from app.extensions import db
from app.models import Badge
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


@pytest.fixture
def client(app):
    return app.test_client()
