import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template

from app.extensions import csrf, db, login_manager, migrate


def create_app(test_config=None):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL") or "sqlite:///questup.db",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing. Configure it in your .env file.")

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app import models  # noqa: F401 - registers models for migrations
    from app.routes.auth import bp as auth_bp
    from app.routes.pages import bp as pages_bp
    from app.routes.tasks import bp as tasks_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(tasks_bp)

    @app.get("/health")
    def health():
        return jsonify(status="ok", application="QuestUp"), 200

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", message="Page not found"), 404

    return app
