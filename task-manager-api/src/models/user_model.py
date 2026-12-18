from sqlalchemy import func

from src.database import commit, db
from src.utils.constants import ROLE_USER
from src.utils.errors import ConflictError, NotFoundError
from src.utils.security import hash_password, verify_password
from src.utils.time import utcnow


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default=ROLE_USER)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    # Deleting a user deletes their tasks in the same unit of work.
    tasks = db.relationship("Task", back_populates="user", cascade="save-update, merge, delete")

    # ------------------------------------------------------------ domain rules

    def set_password(self, raw_password):
        self.password = hash_password(raw_password)

    def check_password(self, raw_password):
        """Verifies the password; transparently upgrades a legacy MD5 hash after a successful check."""
        is_valid, needs_rehash = verify_password(self.password, raw_password)
        if is_valid and needs_rehash:
            self.set_password(raw_password)
            commit()
        return is_valid

    # ------------------------------------------------------------ serialization (never exposes the hash)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "active": self.active,
            "created_at": str(self.created_at),
        }

    # ------------------------------------------------------------ persistence

    @classmethod
    def get_or_fail(cls, user_id):
        user = db.session.get(cls, user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")
        return user

    @classmethod
    def exists(cls, user_id):
        return db.session.get(cls, user_id) is not None

    @classmethod
    def find_by_email(cls, email):
        return db.session.scalars(db.select(cls).where(cls.email == email)).first()

    @classmethod
    def ensure_email_available(cls, email, current_user_id=None):
        existing = cls.find_by_email(email)
        if existing and existing.id != current_user_id:
            raise ConflictError("Email já cadastrado")

    @classmethod
    def list_with_task_counts(cls):
        from src.models.task_model import Task

        query = (
            db.select(cls, func.count(Task.id))
            .outerjoin(Task, Task.user_id == cls.id)
            .group_by(cls.id)
            .order_by(cls.id)
        )
        return db.session.execute(query).all()

    @classmethod
    def list_all(cls):
        return db.session.scalars(db.select(cls).order_by(cls.id)).all()

    @classmethod
    def count(cls):
        return db.session.scalar(db.select(func.count(cls.id)))

    @classmethod
    def create(cls, name, email, password, role):
        user = cls(name=name, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        commit("Erro ao criar usuário")
        return user

    def update(self, fields):
        password = fields.pop("password", None)
        for name, value in fields.items():
            setattr(self, name, value)
        if password is not None:
            self.set_password(password)
        commit("Erro ao atualizar")
        return self

    def delete(self):
        db.session.delete(self)  # cascades to the user's tasks (see relationship above)
        commit("Erro ao deletar")
