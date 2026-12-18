from flask import jsonify

from src.models import User
from src.services import report_service


def summary_report():
    return jsonify(report_service.summary_report()), 200


def user_report(user_id):
    return jsonify(report_service.user_report(User.get_or_fail(user_id))), 200
