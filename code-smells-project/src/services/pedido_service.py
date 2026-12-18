"""Order use cases: spans usuarios + produtos + pedidos and triggers notifications."""
from src.utils.errors import ValidationError


class PedidoService:
    def __init__(self, pedido_model, usuario_model, notificacao_service):
        self._pedidos = pedido_model
        self._usuarios = usuario_model
        self._notificacoes = notificacao_service

    def criar_pedido(self, usuario_id, itens):
        if not self._usuarios.existe(usuario_id):
            raise ValidationError("Usuário não encontrado", with_success_flag=True)
        resultado = self._pedidos.criar(usuario_id, itens)
        self._notificacoes.pedido_criado(resultado["pedido_id"], usuario_id)
        return resultado

    def atualizar_status(self, pedido_id, novo_status):
        self._pedidos.atualizar_status(pedido_id, novo_status)
        self._notificacoes.status_alterado(pedido_id, novo_status)
