"""Single validation layer: one function per payload, shared by create and update."""
import re
from datetime import datetime

from src.utils.constants import (
    COLOR_PATTERN,
    DEFAULT_CATEGORY_COLOR,
    DEFAULT_PRIORITY,
    DUE_DATE_FORMAT,
    EMAIL_PATTERN,
    MAX_PRIORITY,
    MAX_TITLE_LENGTH,
    MIN_PASSWORD_LENGTH,
    MIN_PRIORITY,
    MIN_TITLE_LENGTH,
    TAG_SEPARATOR,
    TASK_STATUS_PENDING,
    VALID_ROLES,
    VALID_TASK_STATUSES,
)
from src.utils.errors import ValidationError


def require_json(payload, allow_empty=False):
    if not isinstance(payload, dict) or (not payload and not allow_empty):
        raise ValidationError("Dados inválidos")
    return payload


# ---------------------------------------------------------------- tasks

def _validate_title(title):
    if not isinstance(title, str):
        raise ValidationError("Título inválido")
    if len(title) < MIN_TITLE_LENGTH:
        raise ValidationError("Título muito curto")
    if len(title) > MAX_TITLE_LENGTH:
        raise ValidationError("Título muito longo")
    return title


def _validate_status(status):
    if status not in VALID_TASK_STATUSES:
        raise ValidationError("Status inválido")
    return status


def _validate_priority(value):
    if isinstance(value, bool):
        raise ValidationError("Prioridade inválida")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if not isinstance(value, int):
        raise ValidationError("Prioridade inválida")
    if not MIN_PRIORITY <= value <= MAX_PRIORITY:
        raise ValidationError(f"Prioridade deve ser entre {MIN_PRIORITY} e {MAX_PRIORITY}")
    return value


def _parse_due_date(value, error_message):
    if not value:
        return None
    try:
        return datetime.strptime(value, DUE_DATE_FORMAT)
    except (TypeError, ValueError):
        raise ValidationError(error_message) from None


def _normalize_tags(tags):
    if tags is None or isinstance(tags, str):
        return tags
    if isinstance(tags, list):
        return TAG_SEPARATOR.join(str(tag) for tag in tags)
    raise ValidationError("Tags inválidas")


def validate_task_create(data):
    data = require_json(data)
    title = data.get("title")
    if not title:
        raise ValidationError("Título é obrigatório")
    fields = {
        "title": _validate_title(title),
        "description": data.get("description", ""),
        "status": _validate_status(data.get("status", TASK_STATUS_PENDING)),
        "priority": _validate_priority(data.get("priority", DEFAULT_PRIORITY)),
        "user_id": data.get("user_id"),
        "category_id": data.get("category_id"),
        "due_date": _parse_due_date(data.get("due_date"), "Formato de data inválido. Use YYYY-MM-DD"),
    }
    if data.get("tags"):
        fields["tags"] = _normalize_tags(data["tags"])
    return fields


def validate_task_update(data):
    data = require_json(data)
    fields = {}
    if "title" in data:
        fields["title"] = _validate_title(data["title"])
    if "description" in data:
        fields["description"] = data["description"]
    if "status" in data:
        fields["status"] = _validate_status(data["status"])
    if "priority" in data:
        fields["priority"] = _validate_priority(data["priority"])
    if "user_id" in data:
        fields["user_id"] = data["user_id"]
    if "category_id" in data:
        fields["category_id"] = data["category_id"]
    if "due_date" in data:
        fields["due_date"] = _parse_due_date(data["due_date"], "Formato de data inválido")
    if "tags" in data:
        fields["tags"] = _normalize_tags(data["tags"])
    return fields


def parse_int_filter(value, error_message):
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        raise ValidationError(error_message) from None


# ---------------------------------------------------------------- users

def _validate_email(email):
    if not isinstance(email, str) or not re.match(EMAIL_PATTERN, email):
        raise ValidationError("Email inválido")
    return email


def _validate_password(password, error_message):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError(error_message)
    return password


def validate_role(role):
    if role not in VALID_ROLES:
        raise ValidationError("Role inválido")
    return role


def validate_user_create(data):
    """Validates format of the create payload. Role is validated separately (after the e-mail uniqueness
    check) to keep the original error precedence."""
    data = require_json(data)
    name, email, password = data.get("name"), data.get("email"), data.get("password")
    if not name:
        raise ValidationError("Nome é obrigatório")
    if not email:
        raise ValidationError("Email é obrigatório")
    if not password:
        raise ValidationError("Senha é obrigatória")
    return {
        "name": name,
        "email": _validate_email(email),
        "password": _validate_password(password, f"Senha deve ter no mínimo {MIN_PASSWORD_LENGTH} caracteres"),
        "role": data.get("role", "user"),
    }


def validate_user_update(data):
    data = require_json(data)
    fields = {}
    if "name" in data:
        if not isinstance(data["name"], str) or not data["name"].strip():
            raise ValidationError("Nome é obrigatório")
        fields["name"] = data["name"]
    if "email" in data:
        fields["email"] = _validate_email(data["email"])
    if "password" in data:
        fields["password"] = _validate_password(data["password"], "Senha muito curta")
    if "role" in data:
        fields["role"] = validate_role(data["role"])
    if "active" in data:
        if not isinstance(data["active"], bool):
            raise ValidationError("Campo active deve ser booleano")
        fields["active"] = data["active"]
    return fields


def validate_login(data):
    data = require_json(data)
    email, password = data.get("email"), data.get("password")
    if not email or not password:
        raise ValidationError("Email e senha são obrigatórios")
    return email, password


# ---------------------------------------------------------------- categories

def _validate_color(color):
    if color is not None and (not isinstance(color, str) or not re.match(COLOR_PATTERN, color)):
        raise ValidationError("Cor inválida")
    return color


def validate_category_create(data):
    data = require_json(data)
    name = data.get("name")
    if not name:
        raise ValidationError("Nome é obrigatório")
    return {
        "name": name,
        "description": data.get("description", ""),
        "color": _validate_color(data.get("color", DEFAULT_CATEGORY_COLOR)),
    }


def validate_category_update(data):
    data = require_json(data, allow_empty=True)
    fields = {}
    if "name" in data:
        if not data["name"]:
            raise ValidationError("Nome é obrigatório")
        fields["name"] = data["name"]
    if "description" in data:
        fields["description"] = data["description"]
    if "color" in data:
        fields["color"] = _validate_color(data["color"])
    return fields
