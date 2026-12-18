"""Composition root: wires config → database → routes → middlewares."""
import logging

from flask import Flask
from flask_cors import CORS

from src.config import Settings
from src.database import db
from src.middlewares.error_handler import register_error_handlers
from src.views import ALL_BLUEPRINTS


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Settings)
    if overrides:
        app.config.update(overrides)

    logging.basicConfig(level=app.config["LOG_LEVEL"], format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    CORS(app, origins=app.config["CORS_ORIGINS"])
    db.init_app(app)

    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)
    register_error_handlers(app)

    with app.app_context():
        db.create_all()  # models are registered through the views → controllers → models imports

    return app
