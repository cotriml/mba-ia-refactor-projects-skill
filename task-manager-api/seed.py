"""Script para popular o banco com dados iniciais (dados de desenvolvimento)."""
from datetime import timedelta

from src.app import create_app
from src.database import db
from src.models import Category, Task, User
from src.utils.time import utcnow

# Development fixtures only — never reuse these credentials outside a local environment.
SEED_USERS = [
    {"name": "João Silva", "email": "joao@email.com", "password": "1234", "role": "admin"},
    {"name": "Maria Santos", "email": "maria@email.com", "password": "abcd", "role": "user"},
    {"name": "Pedro Oliveira", "email": "pedro@email.com", "password": "pass", "role": "manager"},
]

SEED_CATEGORIES = [
    {"name": "Backend", "description": "Tarefas de backend", "color": "#3498db"},
    {"name": "Frontend", "description": "Tarefas de frontend", "color": "#2ecc71"},
    {"name": "DevOps", "description": "Tarefas de infraestrutura", "color": "#e74c3c"},
    {"name": "Bug", "description": "Correção de bugs", "color": "#e67e22"},
]


def _seed_tasks(users, categories, now):
    joao, maria, pedro = users
    backend, frontend, devops, bug = categories
    return [
        {"title": "Implementar autenticação JWT", "description": "Adicionar autenticação real com JWT", "status": "pending", "priority": 1, "user": joao, "category": backend, "due_date": now - timedelta(days=3)},
        {"title": "Criar tela de login", "description": "Tela de login responsiva", "status": "in_progress", "priority": 2, "user": maria, "category": frontend, "due_date": now + timedelta(days=5)},
        {"title": "Configurar CI/CD", "description": "Pipeline com GitHub Actions", "status": "done", "priority": 2, "user": pedro, "category": devops, "tags": "devops,ci,github"},
        {"title": "Corrigir bug no filtro de busca", "description": "Filtro não funciona com caracteres especiais", "status": "pending", "priority": 1, "user": joao, "category": bug, "due_date": now - timedelta(days=1)},
        {"title": "Adicionar paginação na API", "description": "Endpoints retornam todos os registros", "status": "pending", "priority": 3, "user": joao, "category": backend, "due_date": now + timedelta(days=10)},
        {"title": "Escrever testes unitários", "description": "Cobertura mínima de 80%", "status": "pending", "priority": 2, "user": maria, "category": backend},
        {"title": "Documentar API com Swagger", "description": "Gerar documentação automática", "status": "cancelled", "priority": 4, "user": pedro, "category": backend},
        {"title": "Refatorar models", "description": "Melhorar organização dos models", "status": "in_progress", "priority": 3, "user": maria, "category": backend, "tags": "refactor,tech-debt"},
        {"title": "Configurar monitoramento", "description": "Prometheus + Grafana", "status": "pending", "priority": 4, "user": pedro, "category": devops, "due_date": now + timedelta(days=20)},
        {"title": "Melhorar validações de input", "description": "Usar marshmallow ou pydantic", "status": "pending", "priority": 3, "user": joao, "category": backend, "tags": "improvement,validation"},
    ]


def seed_data(app=None):
    app = app or create_app()
    with app.app_context():
        with db.session.begin():  # whole seed is atomic
            db.session.execute(db.delete(Task))
            db.session.execute(db.delete(User))
            db.session.execute(db.delete(Category))

            users = []
            for user_data in SEED_USERS:
                user = User(name=user_data["name"], email=user_data["email"], role=user_data["role"])
                user.set_password(user_data["password"])
                users.append(user)
            categories = [Category(**category_data) for category_data in SEED_CATEGORIES]
            db.session.add_all(users + categories)
            db.session.flush()

            db.session.add_all(Task(**task_data) for task_data in _seed_tasks(users, categories, utcnow()))

        print("Seed concluído com sucesso!")
        print(f"  {User.count()} usuários")
        print(f"  {Category.count()} categorias")
        print(f"  {db.session.scalar(db.select(db.func.count(Task.id)))} tasks")


if __name__ == "__main__":
    seed_data()
