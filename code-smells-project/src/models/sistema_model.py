"""System-level data access: health counts and guarded administrative operations."""
import sqlite3

from src.utils.errors import ValidationError

# Children first, so the reset respects foreign keys.
TABELAS_RESET = ("itens_pedido", "pedidos", "produtos", "usuarios")
_CONTAGENS_SQL = """
    SELECT (SELECT COUNT(*) FROM produtos WHERE ativo = 1) AS produtos,
           (SELECT COUNT(*) FROM usuarios) AS usuarios,
           (SELECT COUNT(*) FROM pedidos) AS pedidos
"""


class SistemaModel:
    def __init__(self, get_db):
        self._get_db = get_db

    def contar_registros(self):
        return dict(self._get_db().execute(_CONTAGENS_SQL).fetchone())

    def resetar(self):
        db = self._get_db()
        with db:
            for tabela in TABELAS_RESET:  # fixed whitelist of identifiers, never user input
                db.execute(f"DELETE FROM {tabela}")

    def consultar_somente_leitura(self, sql):
        """Run one read-only SELECT. The connection is put in query_only mode, so writes are refused by SQLite."""
        if not sql.strip().upper().startswith("SELECT"):
            raise ValidationError("Apenas consultas SELECT são permitidas")
        db = self._get_db()
        db.execute("PRAGMA query_only = ON")
        try:
            return [dict(row) for row in db.execute(sql).fetchall()]
        except (sqlite3.DatabaseError, sqlite3.ProgrammingError, sqlite3.Warning):
            raise ValidationError("Consulta inválida")
        finally:
            db.execute("PRAGMA query_only = OFF")
