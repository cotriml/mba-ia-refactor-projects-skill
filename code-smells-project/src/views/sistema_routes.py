from flask import Blueprint

from src.middlewares.auth import require_admin


def create_blueprint(controller):
    bp = Blueprint("sistema", __name__)
    bp.add_url_rule("/", "index", controller.index, methods=["GET"])
    bp.add_url_rule("/health", "health_check", controller.health_check, methods=["GET"])
    bp.add_url_rule("/admin/reset-db", "reset_database", require_admin(controller.reset_database), methods=["POST"])
    bp.add_url_rule("/admin/query", "executar_query", require_admin(controller.executar_query), methods=["POST"])
    return bp
