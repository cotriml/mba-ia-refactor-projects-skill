"""Produto: persistence and domain constants."""

CATEGORIAS_VALIDAS = ("informatica", "moveis", "vestuario", "geral", "eletronicos", "livros")
CATEGORIA_PADRAO = "geral"
NOME_MIN_LEN = 2
NOME_MAX_LEN = 200

PUBLIC_FIELDS = ("id", "nome", "descricao", "preco", "estoque", "categoria", "ativo", "criado_em")
_SELECT_ATIVOS = "SELECT * FROM produtos WHERE ativo = 1"


def produto_to_dict(row):
    return {campo: row[campo] for campo in PUBLIC_FIELDS}


class ProdutoModel:
    def __init__(self, get_db):
        self._get_db = get_db

    def listar(self):
        rows = self._get_db().execute(_SELECT_ATIVOS + " ORDER BY id").fetchall()
        return [produto_to_dict(row) for row in rows]

    def buscar_por_id(self, produto_id):
        row = self._get_db().execute(_SELECT_ATIVOS + " AND id = ?", (produto_id,)).fetchone()
        return produto_to_dict(row) if row else None

    def buscar(self, termo="", categoria=None, preco_min=None, preco_max=None):
        clauses, params = [], []
        if termo:
            clauses.append("(nome LIKE ? OR descricao LIKE ?)")
            params += [f"%{termo}%", f"%{termo}%"]
        if categoria:
            clauses.append("categoria = ?")
            params.append(categoria)
        if preco_min is not None:
            clauses.append("preco >= ?")
            params.append(preco_min)
        if preco_max is not None:
            clauses.append("preco <= ?")
            params.append(preco_max)
        sql = _SELECT_ATIVOS + "".join(" AND " + clause for clause in clauses) + " ORDER BY id"
        rows = self._get_db().execute(sql, params).fetchall()
        return [produto_to_dict(row) for row in rows]

    def criar(self, produto):
        db = self._get_db()
        with db:
            cursor = db.execute(
                "INSERT INTO produtos (nome, descricao, preco, estoque, categoria) VALUES (?, ?, ?, ?, ?)",
                (produto["nome"], produto["descricao"], produto["preco"], produto["estoque"], produto["categoria"]),
            )
        return cursor.lastrowid

    def atualizar(self, produto_id, produto):
        db = self._get_db()
        with db:
            db.execute(
                "UPDATE produtos SET nome = ?, descricao = ?, preco = ?, estoque = ?, categoria = ? WHERE id = ?",
                (produto["nome"], produto["descricao"], produto["preco"], produto["estoque"],
                 produto["categoria"], produto_id),
            )

    def desativar(self, produto_id):
        """Soft delete: order items keep pointing to an existing product row (referential integrity)."""
        db = self._get_db()
        with db:
            db.execute("UPDATE produtos SET ativo = 0 WHERE id = ?", (produto_id,))
