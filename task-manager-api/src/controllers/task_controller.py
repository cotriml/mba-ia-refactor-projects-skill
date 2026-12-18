import logging

from flask import jsonify, request

from src.models import Category, Task, User
from src.services import report_service
from src.utils.errors import NotFoundError
from src.utils.validators import parse_int_filter, validate_task_create, validate_task_update

logger = logging.getLogger(__name__)


def _ensure_references(fields):
    if fields.get("user_id") and not User.exists(fields["user_id"]):
        raise NotFoundError("Usuário não encontrado")
    if fields.get("category_id") and not Category.exists(fields["category_id"]):
        raise NotFoundError("Categoria não encontrada")


def list_tasks():
    return jsonify([task.to_list_dict() for task in Task.list_all(with_relations=True)]), 200


def get_task(task_id):
    return jsonify(Task.get_or_fail(task_id).to_detail_dict()), 200


def create_task():
    fields = validate_task_create(request.get_json())
    _ensure_references(fields)
    task = Task.create(fields)
    logger.info("Task criada: %s - %s", task.id, task.title)
    return jsonify(task.to_dict()), 201


def update_task(task_id):
    task = Task.get_or_fail(task_id)
    fields = validate_task_update(request.get_json())
    _ensure_references(fields)
    task.update(fields)
    logger.info("Task atualizada: %s", task.id)
    return jsonify(task.to_dict()), 200


def delete_task(task_id):
    Task.get_or_fail(task_id).delete()
    logger.info("Task deletada: %s", task_id)
    return jsonify({"message": "Task deletada com sucesso"}), 200


def search_tasks():
    tasks = Task.search(
        text=request.args.get("q", ""),
        status=request.args.get("status", ""),
        priority=parse_int_filter(request.args.get("priority", ""), "Prioridade inválida"),
        user_id=parse_int_filter(request.args.get("user_id", ""), "user_id inválido"),
    )
    return jsonify([task.to_dict() for task in tasks]), 200


def task_stats():
    return jsonify(report_service.task_stats()), 200
