from flask import Flask
from sqlalchemy.exc import SQLAlchemyError

from routes import register_routes
from services.auth import register_auth_hooks
from services.config import init_app_config
from services.content import time_ago
from services.extensions import db, socketio

import models  # noqa: F401


def create_app():
    app = Flask(__name__)
    init_app_config(app)

    db.init_app(app)
    socketio.init_app(app, async_mode="threading", cors_allowed_origins="*")

    app.jinja_env.filters["time_ago"] = time_ago
    register_auth_hooks(app)
    register_routes(app)
    return app


app = create_app()


def init_db():
    try:
        with app.app_context():
            db.create_all()
    except SQLAlchemyError as exc:
        print(f"Database initialization skipped: {exc}")


if __name__ == "__main__":
    init_db()
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
