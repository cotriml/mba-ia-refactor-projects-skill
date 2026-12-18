import logging

from flask import jsonify, request

from src.models import Task, User
from src.utils.errors import ForbiddenError, UnauthorizedError
from src.utils.validators import validate_login, validate_role, validate_user_create, validate_user_update

logger = logging.getLogger(__name__)


def list_users():
    users = [
        {**user.to_dict(), "task_count": task_count}
        for user, task_count in User.list_with_task_counts()
    ]
    return jsonify(users), 200


def get_user(user_id):
    user = User.get_or_fail(user_id)
    data = user.to_dict()
    data["tasks"] = [task.to_dict() for task in Task.list_by_user(user_id)]
    return jsonify(data), 200


def create_user():
    fields = validate_user_create(request.get_json())
    User.ensure_email_available(fields["email"])
    validate_role(fields["role"])
    user = User.create(**fields)
    logger.info("Usuário criado: %s", user.id)
    return jsonify(user.to_dict()), 201


def update_user(user_id):
    user = User.get_or_fail(user_id)
    fields = validate_user_update(request.get_json())
    if "email" in fields:
        User.ensure_email_available(fields["email"], current_user_id=user_id)
    user.update(fields)
    return jsonify(user.to_dict()), 200


def delete_user(user_id):
    User.get_or_fail(user_id).delete()
    logger.info("Usuário deletado: %s", user_id)
    return jsonify({"message": "Usuário deletado com sucesso"}), 200


def list_user_tasks(user_id):
    User.get_or_fail(user_id)
    return jsonify([task.to_summary_dict() for task in Task.list_by_user(user_id)]), 200


def login():
    email, password = validate_login(request.get_json())
    user = User.find_by_email(email)
    if user is None or not user.check_password(password):
        raise UnauthorizedError("Credenciais inválidas")
    if not user.active:
        raise ForbiddenError("Usuário inativo")
    return jsonify({
        "message": "Login realizado com sucesso",
        "user": user.to_dict(),
        # Placeholder token kept for contract compatibility: the API has no authentication system yet (AP06).
        "token": f"fake-jwt-token-{user.id}",
    }), 200
