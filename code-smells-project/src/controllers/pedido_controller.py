"""Pedido controller: HTTP flow only; business rules live in PedidoService / PedidoModel."""
from flask import jsonify, request

from src.utils.validators import validar_pedido, validar_status


class PedidoController:
    def __init__(self, pedido_service, pedido_model):
        self._service = pedido_service
        self._pedidos = pedido_model

    def criar_pedido(self):
        dados = validar_pedido(request.get_json(silent=True))
        resultado = self._service.criar_pedido(dados["usuario_id"], dados["itens"])
        return jsonify({"dados": resultado, "sucesso": True, "mensagem": "Pedido criado com sucesso"}), 201

    def listar_todos_pedidos(self):
        return jsonify({"dados": self._pedidos.listar(), "sucesso": True}), 200

    def listar_pedidos_usuario(self, usuario_id):
        return jsonify({"dados": self._pedidos.listar(usuario_id=usuario_id), "sucesso": True}), 200

    def atualizar_status_pedido(self, pedido_id):
        self._service.atualizar_status(pedido_id, validar_status(request.get_json(silent=True)))
        return jsonify({"sucesso": True, "mensagem": "Status atualizado"}), 200
