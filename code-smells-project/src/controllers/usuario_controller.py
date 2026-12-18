"""Usuario controller: HTTP flow only. Never logs e-mails or passwords."""
import logging

from flask import jsonify, request

from src.utils.errors import ConflictError, NotFoundError, UnauthorizedError
from src.utils.validators import validar_login, validar_usuario

logger = logging.getLogger(__name__)


class UsuarioController:
    def __init__(self, usuario_model):
        self._usuarios = usuario_model

    def listar_usuarios(self):
        return jsonify({"dados": self._usuarios.listar(), "sucesso": True}), 200

    def buscar_usuario(self, usuario_id):
        usuario = self._usuarios.buscar_por_id(usuario_id)
        if usuario is None:
            raise NotFoundError("Usuário não encontrado")
        return jsonify({"dados": usuario, "sucesso": True}), 200

    def criar_usuario(self):
        dados = validar_usuario(request.get_json(silent=True))
        if self._usuarios.email_cadastrado(dados["email"]):
            raise ConflictError("Email já cadastrado")
        novo_id = self._usuarios.criar(dados["nome"], dados["email"], dados["senha"])
        logger.info("Usuário criado: id %s", novo_id)
        return jsonify({"dados": {"id": novo_id}, "sucesso": True}), 201

    def login(self):
        credenciais = validar_login(request.get_json(silent=True))
        usuario = self._usuarios.autenticar(credenciais["email"], credenciais["senha"])
        if usuario is None:
            logger.info("Login falhou")
            raise UnauthorizedError("Email ou senha inválidos", with_success_flag=True)
        logger.info("Login bem-sucedido: usuário %s", usuario["id"])
        return jsonify({"dados": usuario, "sucesso": True, "mensagem": "Login OK"}), 200
