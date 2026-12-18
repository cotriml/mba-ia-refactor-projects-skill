"""Composition root: the only place where concrete dependencies are chosen and wired."""
import logging

from flask import Flask
from flask_cors import CORS

from src import database
from src.config import Settings, load_settings
from src.controllers import (PedidoController, ProdutoController, RelatorioController, SistemaController,
                             UsuarioController)
from src.middlewares.error_handler import register_error_handlers
from src.models import PedidoModel, ProdutoModel, SistemaModel, UsuarioModel
from src.services import NotificacaoService, PedidoService, RelatorioService
from src.views import pedido_routes, produto_routes, relatorio_routes, sistema_routes, usuario_routes


def create_app(settings: Settings = None):
    settings = settings or load_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.secret_key,
        DEBUG=settings.debug,
        DATABASE_PATH=settings.database_path,
        ADMIN_TOKEN=settings.admin_token,
    )
    CORS(app, origins=settings.cors_origins)
    database.init_app(app, settings.seed_admin_password)

    # Models (data access) — receive the connection provider.
    get_db = database.get_db
    produto_model = ProdutoModel(get_db)
    usuario_model = UsuarioModel(get_db)
    pedido_model = PedidoModel(get_db)
    sistema_model = SistemaModel(get_db)

    # Services (use cases spanning entities / side effects).
    pedido_service = PedidoService(pedido_model, usuario_model, NotificacaoService())
    relatorio_service = RelatorioService(pedido_model)

    # Controllers → views (route tables).
    app.register_blueprint(produto_routes.create_blueprint(ProdutoController(produto_model)))
    app.register_blueprint(usuario_routes.create_blueprint(UsuarioController(usuario_model)))
    app.register_blueprint(pedido_routes.create_blueprint(PedidoController(pedido_service, pedido_model)))
    app.register_blueprint(relatorio_routes.create_blueprint(RelatorioController(relatorio_service)))
    app.register_blueprint(sistema_routes.create_blueprint(SistemaController(sistema_model, settings)))

    register_error_handlers(app)
    return app
