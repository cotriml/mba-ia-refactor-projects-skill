from sqlalchemy.orm import joinedload

from src.database import commit, db
from src.utils.constants import CLOSED_TASK_STATUSES, DEFAULT_PRIORITY, TAG_SEPARATOR, TASK_STATUS_PENDING
from src.utils.errors import NotFoundError
from src.utils.time import utcnow


def _format_datetime(value):
    return str(value) if value else None


class Task(db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(50), default=TASK_STATUS_PENDING)
    priority = db.Column(db.Integer, default=DEFAULT_PRIORITY)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    due_date = db.Column(db.DateTime, nullable=True)
    tags = db.Column(db.String(500), nullable=True)

    user = db.relationship("User", back_populates="tasks")
    category = db.relationship("Category", back_populates="tasks")

    # ------------------------------------------------------------ domain rules

    def is_overdue(self, now=None):
        now = now or utcnow()
        return bool(self.due_date and self.due_date < now and self.status not in CLOSED_TASK_STATUSES)

    def days_overdue(self, now=None):
        now = now or utcnow()
        return (now - self.due_date).days

    # ------------------------------------------------------------ serialization

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "user_id": self.user_id,
            "category_id": self.category_id,
            "created_at": str(self.created_at),
            "updated_at": str(self.updated_at),
            "due_date": _format_datetime(self.due_date),
            "tags": self.tags.split(TAG_SEPARATOR) if self.tags else [],
        }

    def to_detail_dict(self):
        data = self.to_dict()
        data["overdue"] = self.is_overdue()
        return data

    def to_list_dict(self):
        data = self.to_detail_dict()
        data["user_name"] = self.user.name if self.user else None
        data["category_name"] = self.category.name if self.category else None
        return data

    def to_summary_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "created_at": str(self.created_at),
            "due_date": _format_datetime(self.due_date),
            "overdue": self.is_overdue(),
        }

    def to_overdue_dict(self, now=None):
        return {
            "id": self.id,
            "title": self.title,
            "due_date": str(self.due_date),
            "days_overdue": self.days_overdue(now),
        }

    # ------------------------------------------------------------ persistence

    @classmethod
    def get_or_fail(cls, task_id):
        task = db.session.get(cls, task_id)
        if task is None:
            raise NotFoundError("Task não encontrada")
        return task

    @classmethod
    def list_all(cls, with_relations=False):
        query = db.select(cls).order_by(cls.id)
        if with_relations:
            query = query.options(joinedload(cls.user), joinedload(cls.category))
        return db.session.scalars(query).all()

    @classmethod
    def list_by_user(cls, user_id):
        return db.session.scalars(db.select(cls).where(cls.user_id == user_id).order_by(cls.id)).all()

    @classmethod
    def search(cls, text=None, status=None, priority=None, user_id=None):
        query = db.select(cls)
        if text:
            pattern = f"%{text}%"  # bound parameter, not SQL interpolation
            query = query.where(db.or_(cls.title.like(pattern), cls.description.like(pattern)))
        if status:
            query = query.where(cls.status == status)
        if priority is not None:
            query = query.where(cls.priority == priority)
        if user_id is not None:
            query = query.where(cls.user_id == user_id)
        return db.session.scalars(query.order_by(cls.id)).all()

    @classmethod
    def create(cls, fields):
        task = cls(**fields)
        db.session.add(task)
        commit("Erro ao criar task")
        return task

    def update(self, fields):
        for name, value in fields.items():
            setattr(self, name, value)
        self.updated_at = utcnow()
        commit("Erro ao atualizar")
        return self

    def delete(self):
        db.session.delete(self)
        commit("Erro ao deletar")
