"""Usuario: persistence, public serialization (never exposes the password) and authentication."""
from src.utils.security import hash_password, verify_password

TIPO_CLIENTE = "cliente"
PUBLIC_FIELDS = ("id", "nome", "email", "tipo", "criado_em")
LOGIN_FIELDS = ("id", "nome", "email", "tipo")


def usuario_to_dict(row, fields=PUBLIC_FIELDS):
    return {campo: row[campo] for campo in fields}


class UsuarioModel:
    def __init__(self, get_db):
        self._get_db = get_db

    def listar(self):
        rows = self._get_db().execute("SELECT * FROM usuarios ORDER BY id").fetchall()
        return [usuario_to_dict(row) for row in rows]

    def buscar_por_id(self, usuario_id):
        row = self._get_db().execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
        return usuario_to_dict(row) if row else None

    def existe(self, usuario_id):
        return self._get_db().execute("SELECT 1 FROM usuarios WHERE id = ?", (usuario_id,)).fetchone() is not None

    def email_cadastrado(self, email):
        return self._get_db().execute("SELECT 1 FROM usuarios WHERE email = ?", (email,)).fetchone() is not None

    def criar(self, nome, email, senha, tipo=TIPO_CLIENTE):
        db = self._get_db()
        with db:
            cursor = db.execute(
                "INSERT INTO usuarios (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
                (nome, email, hash_password(senha), tipo),
            )
        return cursor.lastrowid

    def autenticar(self, email, senha):
        """Return the login view of the user when the credentials match, else None."""
        db = self._get_db()
        row = db.execute("SELECT * FROM usuarios WHERE email = ? ORDER BY id LIMIT 1", (email,)).fetchone()
        if row is None:
            return None
        valida, precisa_rehash = verify_password(row["senha"], senha)
        if not valida:
            return None
        if precisa_rehash:
            with db:
                db.execute("UPDATE usuarios SET senha = ? WHERE id = ?", (hash_password(senha), row["id"]))
        return usuario_to_dict(row, LOGIN_FIELDS)
