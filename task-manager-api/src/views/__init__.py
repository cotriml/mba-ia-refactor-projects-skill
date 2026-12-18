from src.views.category_routes import category_bp
from src.views.health_routes import health_bp
from src.views.report_routes import report_bp
from src.views.task_routes import task_bp
from src.views.user_routes import user_bp

ALL_BLUEPRINTS = (health_bp, task_bp, user_bp, report_bp, category_bp)
