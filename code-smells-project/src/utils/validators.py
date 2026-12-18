"""Single validation layer: one function per payload, raising ValidationError (→ HTTP 400)."""
from src.models.pedido_model import STATUS_VALIDOS
from src.models.produto_model import CATEGORIA_PADRAO, CATEGORIAS_VALIDAS, NOME_MAX_LEN, NOME_MIN_LEN
from src.utils.errors import ValidationError


def require_json(payload):
    if not isinstance(payload, dict) or not payload:
        raise ValidationError("Dados inválidos")
    return payload


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _as_int(value, message):
    if _is_number(value) and float(value).is_integer():
        return int(value)
    raise ValidationError(message)


def validar_produto(payload):
    """Used by both create and update, so the rules can never diverge again."""
    dados = require_json(payload)
    for campo, mensagem in (("nome", "Nome é obrigatório"), ("preco", "Preço é obrigatório"),
                            ("estoque", "Estoque é obrigatório")):
        if campo not in dados:
            raise ValidationError(mensagem)

    nome = dados["nome"]
    descricao = dados.get("descricao", "")
    preco = dados["preco"]
    categoria = dados.get("categoria", CATEGORIA_PADRAO)

    if not isinstance(nome, str):
        raise ValidationError("Nome deve ser texto")
    if not isinstance(descricao, str):
        raise ValidationError("Descrição deve ser texto")
    if not _is_number(preco):
        raise ValidationError("Preço deve ser numérico")
    estoque = _as_int(dados["estoque"], "Estoque deve ser um número inteiro")

    if preco < 0:
        raise ValidationError("Preço não pode ser negativo")
    if estoque < 0:
        raise ValidationError("Estoque não pode ser negativo")
    if len(nome) < NOME_MIN_LEN:
        raise ValidationError("Nome muito curto")
    if len(nome) > NOME_MAX_LEN:
        raise ValidationError("Nome muito longo")
    if categoria not in CATEGORIAS_VALIDAS:
        raise ValidationError("Categoria inválida. Válidas: " + str(list(CATEGORIAS_VALIDAS)))

    return {"nome": nome, "descricao": descricao, "preco": preco, "estoque": estoque, "categoria": categoria}


def validar_filtros_busca(args):
    def _preco(nome):
        valor = args.get(nome)
        if not valor:
            return None
        try:
            return float(valor)
        except ValueError:
            raise ValidationError("Filtro de preço inválido")

    return {
        "termo": args.get("q", ""),
        "categoria": args.get("categoria") or None,
        "preco_min": _preco("preco_min"),
        "preco_max": _preco("preco_max"),
    }


def validar_usuario(payload):
    dados = require_json(payload)
    nome, email, senha = dados.get("nome", ""), dados.get("email", ""), dados.get("senha", "")
    if not nome or not email or not senha:
        raise ValidationError("Nome, email e senha são obrigatórios")
    if not all(isinstance(valor, str) for valor in (nome, email, senha)):
        raise ValidationError("Nome, email e senha devem ser texto")
    local, _, dominio = email.partition("@")
    if not local or "." not in dominio:
        raise ValidationError("Email inválido")
    return {"nome": nome, "email": email, "senha": senha}


def validar_login(payload):
    dados = require_json(payload)
    email, senha = dados.get("email", ""), dados.get("senha", "")
    if not email or not senha:
        raise ValidationError("Email e senha são obrigatórios")
    if not isinstance(email, str) or not isinstance(senha, str):
        raise ValidationError("Email ou senha inválidos")
    return {"email": email, "senha": senha}


def validar_pedido(payload):
    dados = require_json(payload)
    usuario_id = dados.get("usuario_id")
    itens = dados.get("itens", [])
    if not usuario_id:
        raise ValidationError("Usuario ID é obrigatório")
    usuario_id = _as_int(usuario_id, "Usuario ID inválido")
    if not itens:
        raise ValidationError("Pedido deve ter pelo menos 1 item")
    if not isinstance(itens, list):
        raise ValidationError("Itens devem ser uma lista")

    itens_validos = []
    for item in itens:
        if not isinstance(item, dict) or "produto_id" not in item or "quantidade" not in item:
            raise ValidationError("Item inválido: produto_id e quantidade são obrigatórios")
        produto_id = _as_int(item["produto_id"], "Produto ID inválido")
        quantidade = _as_int(item["quantidade"], "Quantidade deve ser um inteiro positivo")
        if quantidade <= 0:
            raise ValidationError("Quantidade deve ser um inteiro positivo")
        itens_validos.append({"produto_id": produto_id, "quantidade": quantidade})
    return {"usuario_id": usuario_id, "itens": itens_validos}


def validar_status(payload):
    status = require_json(payload).get("status", "")
    if status not in STATUS_VALIDOS:
        raise ValidationError("Status inválido")
    return status
