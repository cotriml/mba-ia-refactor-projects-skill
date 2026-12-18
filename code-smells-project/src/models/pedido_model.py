"""Pedido: persistence of orders/items, atomic creation and sales summary."""
from src.utils.errors import ValidationError

STATUS_PENDENTE = "pendente"
STATUS_APROVADO = "aprovado"
STATUS_ENVIADO = "enviado"
STATUS_ENTREGUE = "entregue"
STATUS_CANCELADO = "cancelado"
STATUS_VALIDOS = (STATUS_PENDENTE, STATUS_APROVADO, STATUS_ENVIADO, STATUS_ENTREGUE, STATUS_CANCELADO)
PRODUTO_DESCONHECIDO = "Desconhecido"

_LISTAGEM_SQL = """
    SELECT p.id, p.usuario_id, p.status, p.total, p.criado_em,
           i.produto_id, i.quantidade, i.preco_unitario,
           COALESCE(pr.nome, ?) AS produto_nome
    FROM pedidos p
    LEFT JOIN itens_pedido i ON i.pedido_id = p.id
    LEFT JOIN produtos pr ON pr.id = i.produto_id
"""


class PedidoModel:
    def __init__(self, get_db):
        self._get_db = get_db

    def criar(self, usuario_id, itens):
        """Create order + items + stock decrement in one transaction (all or nothing)."""
        db = self._get_db()
        with db:
            total = 0
            precos = {}
            for item in itens:
                produto = db.execute(
                    "SELECT id, nome, preco, estoque FROM produtos WHERE id = ? AND ativo = 1",
                    (item["produto_id"],),
                ).fetchone()
                if produto is None:
                    raise ValidationError(f"Produto {item['produto_id']} não encontrado", with_success_flag=True)
                if produto["estoque"] < item["quantidade"]:
                    raise ValidationError(f"Estoque insuficiente para {produto['nome']}", with_success_flag=True)
                precos[produto["id"]] = produto["preco"]
                total = total + (produto["preco"] * item["quantidade"])

            pedido_id = db.execute(
                "INSERT INTO pedidos (usuario_id, status, total) VALUES (?, ?, ?)",
                (usuario_id, STATUS_PENDENTE, total),
            ).lastrowid
            for item in itens:
                db.execute(
                    "INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario) VALUES (?, ?, ?, ?)",
                    (pedido_id, item["produto_id"], item["quantidade"], precos[item["produto_id"]]),
                )
                # Conditional decrement: protects against concurrent orders and repeated items overselling.
                baixa = db.execute(
                    "UPDATE produtos SET estoque = estoque - ? WHERE id = ? AND estoque >= ?",
                    (item["quantidade"], item["produto_id"], item["quantidade"]),
                )
                if baixa.rowcount != 1:
                    raise ValidationError(f"Estoque insuficiente para produto {item['produto_id']}",
                                          with_success_flag=True)
        return {"pedido_id": pedido_id, "total": total}

    def listar(self, usuario_id=None):
        sql, params = _LISTAGEM_SQL, [PRODUTO_DESCONHECIDO]
        if usuario_id is not None:
            sql += " WHERE p.usuario_id = ?"
            params.append(usuario_id)
        rows = self._get_db().execute(sql + " ORDER BY p.id, i.id", params).fetchall()

        pedidos = {}
        for row in rows:
            pedido = pedidos.setdefault(row["id"], {
                "id": row["id"],
                "usuario_id": row["usuario_id"],
                "status": row["status"],
                "total": row["total"],
                "criado_em": row["criado_em"],
                "itens": [],
            })
            if row["produto_id"] is not None:
                pedido["itens"].append({
                    "produto_id": row["produto_id"],
                    "produto_nome": row["produto_nome"],
                    "quantidade": row["quantidade"],
                    "preco_unitario": row["preco_unitario"],
                })
        return list(pedidos.values())

    def atualizar_status(self, pedido_id, novo_status):
        db = self._get_db()
        with db:
            db.execute("UPDATE pedidos SET status = ? WHERE id = ?", (novo_status, pedido_id))

    def resumo_vendas(self):
        row = self._get_db().execute(
            """
            SELECT COUNT(*) AS total_pedidos,
                   COALESCE(SUM(total), 0) AS faturamento,
                   COALESCE(SUM(status = ?), 0) AS pendentes,
                   COALESCE(SUM(status = ?), 0) AS aprovados,
                   COALESCE(SUM(status = ?), 0) AS cancelados
            FROM pedidos
            """,
            (STATUS_PENDENTE, STATUS_APROVADO, STATUS_CANCELADO),
        ).fetchone()
        return dict(row)
