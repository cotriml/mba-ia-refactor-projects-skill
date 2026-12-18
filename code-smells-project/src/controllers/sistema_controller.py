"""System controller: index, health check and (guarded) administrative operations."""
import logging
import sqlite3

from flask import jsonify, request

from src.utils.errors import ValidationError

logger = logging.getLogger(__name__)

ENDPOINTS_PUBLICOS = {
    "produtos": "/produtos",
    "usuarios": "/usuarios",
    "pedidos": "/pedidos",
    "login": "/login",
    "relatorios": "/relatorios/vendas",
    "health": "/health",
}


class SistemaController:
    def __init__(self, sistema_model, settings):
        self._sistema = sistema_model
        self._settings = settings

    def index(self):
        return jsonify({
            "mensagem": "Bem-vindo à API da Loja",
            "versao": self._settings.version,
            "endpoints": ENDPOINTS_PUBLICOS,
        })

    def health_check(self):
        try:
            counts = self._sistema.contar_registros()
        except sqlite3.Error:
            logger.exception("Health check: banco de dados indisponível")
            return jsonify({"status": "erro", "detalhes": "Banco de dados indisponível"}), 500
        return jsonify({
            "status": "ok",
            "database": "connected",
            "counts": counts,
            "versao": self._settings.version,
            "ambiente": self._settings.environment,
        }), 200

    def reset_database(self):
        self._sistema.resetar()
        logger.warning("Banco de dados resetado por um administrador")
        return jsonify({"mensagem": "Banco de dados resetado", "sucesso": True}), 200

    def executar_query(self):
        dados = request.get_json(silent=True) or {}
        query = dados.get("sql", "")
        if not query or not isinstance(query, str):
            raise ValidationError("Query não informada")
        resultado = self._sistema.consultar_somente_leitura(query)
        return jsonify({"dados": resultado, "sucesso": True}), 200
