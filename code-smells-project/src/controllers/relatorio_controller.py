"""Relatorio controller."""
from flask import jsonify


class RelatorioController:
    def __init__(self, relatorio_service):
        self._service = relatorio_service

    def relatorio_vendas(self):
        return jsonify({"dados": self._service.relatorio_vendas(), "sucesso": True}), 200
