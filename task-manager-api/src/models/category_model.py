from sqlalchemy import func

from src.database import commit, db
from src.utils.constants import DEFAULT_CATEGORY_COLOR
from src.utils.errors import NotFoundError
from src.utils.time import utcnow


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(300), nullable=True)
    color = db.Column(db.String(7), default=DEFAULT_CATEGORY_COLOR)
    created_at = db.Column(db.DateTime, default=utcnow)

    # Default cascade: deleting a category sets category_id = NULL on its tasks (original behavior).
    tasks = db.relationship("Task", back_populates="category")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "color": self.color,
            "created_at": str(self.created_at),
        }

    @classmethod
    def get_or_fail(cls, category_id):
        category = db.session.get(cls, category_id)
        if category is None:
            raise NotFoundError("Categoria não encontrada")
        return category

    @classmethod
    def exists(cls, category_id):
        return db.session.get(cls, category_id) is not None

    @classmethod
    def count(cls):
        return db.session.scalar(db.select(func.count(cls.id)))

    @classmethod
    def list_with_task_counts(cls):
        from src.models.task_model import Task

        query = (
            db.select(cls, func.count(Task.id))
            .outerjoin(Task, Task.category_id == cls.id)
            .group_by(cls.id)
            .order_by(cls.id)
        )
        return db.session.execute(query).all()

    @classmethod
    def create(cls, fields):
        category = cls(**fields)
        db.session.add(category)
        commit("Erro ao criar categoria")
        return category

    def update(self, fields):
        for name, value in fields.items():
            setattr(self, name, value)
        commit("Erro ao atualizar")
        return self

    def delete(self):
        db.session.delete(self)
        commit("Erro ao deletar")
