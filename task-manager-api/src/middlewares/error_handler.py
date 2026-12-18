"""Centralized error handling: typed errors → `{"error": message}` with the right status code."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

from src.database import db
from src.utils.errors import AppError

logger = logging.getLogger(__name__)

ERROR_KEY = "error"  # key used by the original API


def register_error_handlers(app):
    @app.errorhandler(AppError)
    def handle_app_error(err):
        db.session.rollback()
        return jsonify({ERROR_KEY: err.message}), err.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        return jsonify({ERROR_KEY: err.description}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        db.session.rollback()
        logger.exception("Unhandled error")
        return jsonify({ERROR_KEY: "Erro interno"}), 500
