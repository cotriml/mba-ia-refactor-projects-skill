"""Produto controller: HTTP flow only (parse → validate → model → response)."""
import logging

from flask import jsonify, request

from src.utils.errors import NotFoundError
from src.utils.validators import validar_filtros_busca, validar_produto

logger = logging.getLogger(__name__)
PRODUTO_NAO_ENCONTRADO = "Produto não encontrado"


class ProdutoController:
    def __init__(self, produto_model):
        self._produtos = produto_model

    def _obter(self, produto_id, with_success_flag=False):
        produto = self._produtos.buscar_por_id(produto_id)
        if produto is None:
            raise NotFoundError(PRODUTO_NAO_ENCONTRADO, with_success_flag=with_success_flag)
        return produto

    def listar_produtos(self):
        produtos = self._produtos.listar()
        logger.info("Listando %d produtos", len(produtos))
        return jsonify({"dados": produtos, "sucesso": True}), 200

    def buscar_produto(self, produto_id):
        return jsonify({"dados": self._obter(produto_id, with_success_flag=True), "sucesso": True}), 200

    def buscar_produtos(self):
        resultados = self._produtos.buscar(**validar_filtros_busca(request.args))
        return jsonify({"dados": resultados, "total": len(resultados), "sucesso": True}), 200

    def criar_produto(self):
        produto = validar_produto(request.get_json(silent=True))
        novo_id = self._produtos.criar(produto)
        logger.info("Produto criado com ID %s", novo_id)
        return jsonify({"dados": {"id": novo_id}, "sucesso": True, "mensagem": "Produto criado"}), 201

    def atualizar_produto(self, produto_id):
        self._obter(produto_id)
        self._produtos.atualizar(produto_id, validar_produto(request.get_json(silent=True)))
        return jsonify({"sucesso": True, "mensagem": "Produto atualizado"}), 200

    def deletar_produto(self, produto_id):
        self._obter(produto_id)
        self._produtos.desativar(produto_id)
        logger.info("Produto %s deletado", produto_id)
        return jsonify({"sucesso": True, "mensagem": "Produto deletado"}), 200
