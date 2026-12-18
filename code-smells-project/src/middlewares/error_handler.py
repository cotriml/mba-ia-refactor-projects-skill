"""Centralized error handling: typed errors → JSON, unexpected errors → generic 500 (logged, never leaked)."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

from src.utils.errors import AppError

logger = logging.getLogger(__name__)
ERROR_KEY = "erro"  # key used by the original API


def register_error_handlers(app):
    @app.errorhandler(AppError)
    def handle_app_error(err):
        body = {ERROR_KEY: err.message}
        if err.with_success_flag:
            body["sucesso"] = False
        return jsonify(body), err.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        return err  # keep Flask's default response for unknown routes / methods

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        logger.exception("Erro não tratado")
        return jsonify({ERROR_KEY: "Erro interno do servidor"}), 500
