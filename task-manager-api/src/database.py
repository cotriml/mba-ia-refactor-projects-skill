"""ORM extension instance (app-scoped, initialized in create_app) and the transaction helper."""
import logging

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import SQLAlchemyError

from src.utils.errors import PersistenceError

logger = logging.getLogger(__name__)

db = SQLAlchemy()


def commit(error_message="Erro interno"):
    """Commits the current unit of work; rolls back and raises a typed error on failure."""
    try:
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("Database commit failed")
        raise PersistenceError(error_message) from exc
