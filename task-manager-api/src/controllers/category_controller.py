from flask import jsonify, request

from src.models import Category
from src.utils.validators import validate_category_create, validate_category_update


def list_categories():
    categories = [
        {**category.to_dict(), "task_count": task_count}
        for category, task_count in Category.list_with_task_counts()
    ]
    return jsonify(categories), 200


def create_category():
    category = Category.create(validate_category_create(request.get_json()))
    return jsonify(category.to_dict()), 201


def update_category(category_id):
    category = Category.get_or_fail(category_id)
    category.update(validate_category_update(request.get_json()))
    return jsonify(category.to_dict()), 200


def delete_category(category_id):
    Category.get_or_fail(category_id).delete()
    return jsonify({"message": "Categoria deletada"}), 200
