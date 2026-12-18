# Refactoring Playbook (Phase 3)

Concrete transformation patterns. Each pattern lists the anti-patterns it fixes, the steps, and
**before/after** code in Python (Flask) and JavaScript (Express). Adapt names to the target project; keep
the public contract (routes, payload fields, response keys) unchanged.

| Pattern | Fixes |
|---|---|
| P01 Extract configuration to env-driven module | AP01, AP11 |
| P02 Parameterized queries | AP02 |
| P03 Split God Class/File into MVC layers | AP03, AP09 |
| P04 Secure password hashing with legacy upgrade | AP04 |
| P05 Public serializers & log hygiene | AP05, AP14 |
| P06 Guard or remove administrative endpoints | AP06, AP11 |
| P07 Move business rules out of controllers | AP07, AP14 |
| P08 Replace global mutable state with app-scoped / injected resources | AP08, AP09 |
| P09 Transaction boundaries & referential cleanup | AP10 |
| P10 Eliminate N+1 queries | AP12 |
| P11 Centralized error handling with typed errors | AP15 |
| P12 Single validation layer | AP13 |
| P13 Replace deprecated APIs | AP16 |
| P14 Callbacks → async/await | AP17 |
| P15 Readability: constants, naming, logging, dead code, boolean expressions | AP18–AP22 |

---

## P01 — Extract configuration to an env-driven module
**Steps:** create `config/settings.py` (or `config/index.js`); move every literal secret/flag there reading
from env; no literal default for secrets (ephemeral random in dev); add `.env.example`; inject config via
the app factory.

**Before (Python)**
```python
app = Flask(__name__)
app.config["SECRET_KEY"] = "minha-chave-super-secreta-123"
app.config["DEBUG"] = True
...
app.run(host="0.0.0.0", port=5000, debug=True)
```
**After (Python)** — `src/config/settings.py`
```python
import os
import secrets

def _bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes")

class Settings:
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)  # never a literal
    DEBUG = _bool("FLASK_DEBUG", False)
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))
    DATABASE_PATH = os.environ.get("DATABASE_PATH", "loja.db")
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*").split(",")
    ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN")  # admin endpoints disabled when unset
```
```python
# app.py (entry point)
from src.app import create_app
from src.config.settings import Settings

app = create_app()
if __name__ == "__main__":
    app.run(host=Settings.HOST, port=Settings.PORT, debug=Settings.DEBUG)
```

**Before (JS)**
```js
const config = { dbPass: "senha_super_secreta_prod_123", paymentGatewayKey: "pk_live_123", port: 3000 };
```
**After (JS)** — `src/config/index.js`
```js
const crypto = require('crypto');

module.exports = Object.freeze({
  port: Number(process.env.PORT) || 3000,
  dbPath: process.env.DB_PATH || ':memory:',
  paymentGatewayKey: process.env.PAYMENT_GATEWAY_KEY || '',
  smtpUser: process.env.SMTP_USER || '',
  sessionSecret: process.env.SESSION_SECRET || crypto.randomBytes(32).toString('hex'),
  adminToken: process.env.ADMIN_TOKEN || '',
});
```
`.env.example`
```
PORT=3000
PAYMENT_GATEWAY_KEY=
ADMIN_TOKEN=
```

---

## P02 — Parameterized queries
**Steps:** replace every concatenated/interpolated value with driver placeholders; for dynamic filters build
the SQL from fixed fragments + a params list; whitelist identifiers (column names, sort order).

**Before (Python sqlite3)**
```python
cursor.execute("SELECT * FROM usuarios WHERE email = '" + email + "' AND senha = '" + senha + "'")
query = "SELECT * FROM produtos WHERE 1=1"
if termo:
    query += " AND (nome LIKE '%" + termo + "%')"
```
**After**
```python
cursor.execute("SELECT * FROM usuarios WHERE email = ?", (email,))

clauses, params = [], []
if termo:
    clauses.append("(nome LIKE ? OR descricao LIKE ?)")
    params += [f"%{termo}%", f"%{termo}%"]
if categoria:
    clauses.append("categoria = ?")
    params.append(categoria)
sql = "SELECT * FROM produtos" + (" WHERE " + " AND ".join(clauses) if clauses else "")
cursor.execute(sql, params)
```
**Before (JS)**
```js
db.all(`SELECT * FROM courses WHERE title LIKE '%${req.query.q}%'`);
```
**After (JS)**
```js
await db.all('SELECT * FROM courses WHERE title LIKE ?', [`%${q}%`]);
```
**SQLAlchemy:** use column expressions (`Task.title.like(f"%{q}%")` is bound safely) — never `text(f"...")`.

---

## P03 — Split a God Class / God File into MVC layers
**Steps:** (1) list every function/method and tag it ROUTING / HTTP / BUSINESS / DATA; (2) DATA → `models/`,
one module per entity; (3) BUSINESS → model methods or `services/`; (4) HTTP flow → `controllers/`;
(5) ROUTING → `views/`; (6) wire everything in the composition root; (7) delete the old file.

**Before (JS — one class does everything)**
```js
class AppManager {
  constructor() { this.db = new sqlite3.Database(':memory:'); }
  initDb() { /* CREATE TABLE ... INSERT ... */ }
  setupRoutes(app) {
    app.post('/api/checkout', (req, res) => { /* validation + SQL + payment + audit */ });
    app.get('/api/admin/financial-report', (req, res) => { /* nested queries */ });
  }
}
```
**After (JS)**
```js
// src/models/courseModel.js
module.exports = (db) => ({
  findActiveById: (id) => db.get('SELECT * FROM courses WHERE id = ? AND active = 1', [id]),
});

// src/controllers/checkoutController.js
module.exports = ({ checkoutService }) => ({
  async checkout(req, res) {
    const input = validateCheckout(req.body);                 // P12
    const result = await checkoutService.checkout(input);     // business in service
    res.status(200).json({ msg: 'Sucesso', enrollment_id: result.enrollmentId });
  },
});

// src/views/checkoutRoutes.js
const { Router } = require('express');
const asyncHandler = require('../middlewares/asyncHandler');
module.exports = (controller) => Router().post('/api/checkout', asyncHandler(controller.checkout));

// src/app.js (composition root)
function createApp({ config, db }) {
  const app = express();
  app.use(express.json());
  const courseModel = createCourseModel(db);
  const checkoutService = createCheckoutService({ db, courseModel, userModel, paymentGateway, config });
  app.use(checkoutRoutes(createCheckoutController({ checkoutService })));
  app.use(errorHandler);
  return app;
}
```

**Before (Python — models.py with SQL for 4 domains, controllers.py with validation + side effects)**
```python
# controllers.py
def criar_produto():
    dados = request.get_json()
    if "nome" not in dados: return jsonify({"erro": "Nome é obrigatório"}), 400
    ...
    id = models.criar_produto(nome, descricao, preco, estoque, categoria)
```
**After (Python)**
```python
# src/models/produto_model.py
class ProdutoModel:
    def __init__(self, get_db):          # connection provider injected
        self._get_db = get_db
    def criar(self, produto):
        db = self._get_db()
        cur = db.execute(
            "INSERT INTO produtos (nome, descricao, preco, estoque, categoria) VALUES (?, ?, ?, ?, ?)",
            (produto["nome"], produto["descricao"], produto["preco"], produto["estoque"], produto["categoria"]),
        )
        db.commit()
        return cur.lastrowid

# src/controllers/produto_controller.py
def criar_produto():
    dados = validar_produto(request.get_json(silent=True))   # raises ValidationError → 400
    novo_id = produto_model().criar(dados)
    return jsonify({"dados": {"id": novo_id}, "sucesso": True, "mensagem": "Produto criado"}), 201

# src/views/produto_routes.py
bp = Blueprint("produtos", __name__)
bp.add_url_rule("/produtos", view_func=produto_controller.criar_produto, methods=["POST"])
```

---

## P04 — Secure password hashing with transparent legacy upgrade
**Steps:** hash on create/update with a salted adaptive algorithm; on login verify the modern hash, else
verify the legacy format (plaintext/MD5/custom) and **re-hash immediately** so existing users keep working;
hash seed passwords at seed time.

**Before (Python)**
```python
self.password = hashlib.md5(pwd.encode()).hexdigest()
...
return self.password == hashlib.md5(pwd.encode()).hexdigest()
```
**After (Python)** — `werkzeug.security` ships with Flask
```python
import hashlib, hmac
from werkzeug.security import generate_password_hash, check_password_hash

MODERN_PREFIXES = ("scrypt:", "pbkdf2:")

def hash_password(raw):
    return generate_password_hash(raw)

def verify_password(stored, raw):
    """Returns (is_valid, needs_rehash)."""
    if stored and stored.startswith(MODERN_PREFIXES):
        return check_password_hash(stored, raw), False
    legacy = hashlib.md5(raw.encode()).hexdigest()           # or `raw` for plaintext legacy
    ok = hmac.compare_digest(stored or "", legacy)
    return ok, ok

# in the model
def check_password(self, raw):
    ok, needs_rehash = verify_password(self.password, raw)
    if ok and needs_rehash:
        self.password = hash_password(raw)                   # upgrade on successful login
    return ok
```
**Before (JS)**
```js
function badCrypto(pwd) { let h = ""; for (let i = 0; i < 10000; i++) h += Buffer.from(pwd).toString('base64').substring(0, 2); return h.substring(0, 10); }
```
**After (JS)** — `src/services/passwordHasher.js`, Node built-in `crypto`
```js
const crypto = require('crypto');
const KEY_LENGTH = 64;

function hashPassword(plain) {
  const salt = crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(plain, salt, KEY_LENGTH).toString('hex');
  return `scrypt$${salt}$${hash}`;
}

function verifyPassword(plain, stored) {
  const [algorithm, salt, hash] = String(stored).split('$');
  if (algorithm !== 'scrypt') return false;
  const candidate = crypto.scryptSync(plain, salt, KEY_LENGTH);
  return crypto.timingSafeEqual(candidate, Buffer.from(hash, 'hex'));
}

module.exports = { hashPassword, verifyPassword };
```

---

## P05 — Public serializers & log hygiene
**Steps:** one serializer per entity that whitelists public fields; reuse it everywhere (no hand-built dicts);
never return password/hash/secrets; mask sensitive values in logs.

**Before**
```python
return {"id": row["id"], "nome": row["nome"], "email": row["email"], "senha": row["senha"], ...}
```
```js
console.log(`Processando cartão ${cc} na chave ${config.paymentGatewayKey}`);
```
**After**
```python
PUBLIC_FIELDS = ("id", "nome", "email", "tipo", "criado_em")

def to_public_dict(row):
    return {field: row[field] for field in PUBLIC_FIELDS}
```
```js
const maskCard = (card) => `**** **** **** ${String(card).slice(-4)}`;
logger.info(`Processando pagamento do cartão ${maskCard(cardNumber)}`);
```
Health endpoints return status/counts only — never `secret_key`, `debug`, DB paths.

---

## P06 — Guard or remove administrative endpoints
**Scope rule (contract vs. security):** refactoring must not break clients, so apply the guard **only** to
endpoints whose mere existence is an attack primitive:
- endpoints that execute client-provided SQL/code, and
- endpoints that wipe/reset the whole database.

For every other unauthenticated endpoint (regular CRUD deletes, reports, role fields) the project has **no
authentication system to plug into** — adding one is a feature, not a refactoring. Keep those endpoints
public with their original contract, fix what *is* refactoring (cascades, validation, data exposure), and
report AP06 for them as `⚠ pending — requires an authentication feature` in the Phase 3 summary. If the human
explicitly asked for auth when confirming Phase 3, follow the human.

**Steps (guarded endpoints):** the route stays (contract) but requires an admin token from config; when the
token is not configured the guard denies (fail closed, 403). Never execute arbitrary client SQL — restrict to
a single read-only `SELECT`. List the change under "Behavior Changes".

**Before (Python)**
```python
@app.route("/admin/query", methods=["POST"])
def executar_query():
    query = request.get_json().get("sql", "")
    cursor.execute(query)  # arbitrary SQL from the client
```
**After (Python)** — `src/middlewares/auth.py`
```python
import hmac
from functools import wraps
from flask import current_app, request
from src.utils.errors import ForbiddenError

def require_admin(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        expected = current_app.config.get("ADMIN_TOKEN")
        provided = request.headers.get("X-Admin-Token", "")
        if not expected or not hmac.compare_digest(provided, expected):
            raise ForbiddenError("Acesso restrito a administradores")
        return view(*args, **kwargs)
    return wrapper
```
```python
# views: the route still exists, but is guarded and no longer runs arbitrary SQL
bp.add_url_rule("/admin/query", view_func=require_admin(admin_controller.executar_query), methods=["POST"])
# controller: only read-only SELECT statements, single statement
```
**After (JS)**
```js
module.exports = (config) => (req, res, next) => {
  const provided = req.get('X-Admin-Token') || '';
  const ok = config.adminToken && provided.length === config.adminToken.length &&
    crypto.timingSafeEqual(Buffer.from(provided), Buffer.from(config.adminToken));
  return ok ? next() : next(new ForbiddenError('Acesso restrito a administradores'));
};
```

---

## P07 — Move business rules out of controllers/routes
**Steps:** identify formulas, thresholds, status rules and aggregates in handlers; move them to a model method
(rule intrinsic to one entity) or a service (rule spanning entities); the controller calls it.

**Before (Python, rule inside route — duplicated in 4 handlers)**
```python
if t.due_date:
    if t.due_date < datetime.utcnow():
        if t.status != 'done' and t.status != 'cancelled':
            task_data['overdue'] = True
```
**After**
```python
# model
CLOSED_STATUSES = frozenset({"done", "cancelled"})

def is_overdue(self, now=None):
    now = now or utcnow()
    return bool(self.due_date and self.due_date < now and self.status not in CLOSED_STATUSES)

# controller
data = task.to_dict()
data["overdue"] = task.is_overdue()
```
**Before (discount rule in a "model" report function mixed with SQL)**
```python
desconto = 0
if faturamento > 10000: desconto = faturamento * 0.1
elif faturamento > 5000: desconto = faturamento * 0.05
```
**After**
```python
# services/relatorio_service.py
FAIXAS_DESCONTO = ((10000, 0.10), (5000, 0.05), (1000, 0.02))  # (limite, taxa)

def calcular_desconto(faturamento):
    for limite, taxa in FAIXAS_DESCONTO:
        if faturamento > limite:
            return faturamento * taxa
    return 0.0
```
Side effects (notifications) move to a `NotificationService` injected into the use case.

---

## P08 — Replace global mutable state with app-scoped / injected resources
**Before (Python)**
```python
db_connection = None
def get_db():
    global db_connection
    if db_connection is None:
        db_connection = sqlite3.connect("loja.db", check_same_thread=False)
    return db_connection
```
**After (Python)** — one connection per request/app context
```python
import sqlite3
from flask import current_app, g

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE_PATH"])
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        create_schema(get_db())
        seed_if_empty(get_db())
```
**Before (JS)**
```js
let globalCache = {};
function logAndCache(key, data) { globalCache[key] = data; }
```
**After (JS)** — explicit, injectable object with a bounded lifetime
```js
// src/utils/cache.js
module.exports = function createCache() {
  const store = new Map();
  return { set: (k, v) => store.set(k, v), get: (k) => store.get(k) };
};
// composition root: const cache = createCache(); createCheckoutService({ cache, ... })
```

---

## P09 — Transaction boundaries & referential cleanup
**Before (Python)**
```python
for item in itens:  # validation loop
    ...
cursor.execute("INSERT INTO pedidos ...")
for item in itens:
    cursor.execute("INSERT INTO itens_pedido ...")
    cursor.execute("UPDATE produtos SET estoque = estoque - ...")
db.commit()
```
**After (Python sqlite3)** — `with conn:` commits on success and rolls back on exception
```python
def criar(self, usuario_id, itens):
    db = self._get_db()
    with db:  # atomic
        total = 0.0
        precos = {}
        for item in itens:
            produto = db.execute("SELECT id, nome, preco, estoque FROM produtos WHERE id = ?",
                                 (item["produto_id"],)).fetchone()
            if produto is None:
                raise NotFoundError(f"Produto {item['produto_id']} não encontrado")
            if produto["estoque"] < item["quantidade"]:
                raise ValidationError(f"Estoque insuficiente para {produto['nome']}")
            precos[produto["id"]] = produto["preco"]
            total += produto["preco"] * item["quantidade"]
        pedido_id = db.execute("INSERT INTO pedidos (usuario_id, status, total) VALUES (?, 'pendente', ?)",
                               (usuario_id, total)).lastrowid
        for item in itens:
            db.execute("INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario) VALUES (?, ?, ?, ?)",
                       (pedido_id, item["produto_id"], item["quantidade"], precos[item["produto_id"]]))
            db.execute("UPDATE produtos SET estoque = estoque - ? WHERE id = ?",
                       (item["quantidade"], item["produto_id"]))
    return {"pedido_id": pedido_id, "total": total}
```
**After (JS)** — serialized transaction helper in `database/connection.js`
```js
let queue = Promise.resolve();
function transaction(work) {
  const run = queue.then(async () => {
    await exec('BEGIN');
    try { const result = await work(); await exec('COMMIT'); return result; }
    catch (err) { await exec('ROLLBACK'); throw err; }
  });
  queue = run.catch(() => {});
  return run;
}
```
**Referential cleanup:** when deleting a parent, delete/cascade dependents in the same transaction
(`DELETE FROM payments WHERE enrollment_id IN (SELECT id FROM enrollments WHERE user_id = ?)`, then
enrollments, then user), or declare `ON DELETE CASCADE` / ORM `cascade="all, delete-orphan"`.

---

## P10 — Eliminate N+1 queries
**Before (Python)**
```python
for row in pedidos:
    itens = db.execute("SELECT * FROM itens_pedido WHERE pedido_id = " + str(row["id"]))
    for item in itens:
        prod = db.execute("SELECT nome FROM produtos WHERE id = " + str(item["produto_id"]))
```
**After (Python)** — one JOIN, grouped in memory
```python
rows = db.execute("""
    SELECT p.id, p.usuario_id, p.status, p.total, p.criado_em,
           i.produto_id, i.quantidade, i.preco_unitario,
           COALESCE(pr.nome, 'Desconhecido') AS produto_nome
    FROM pedidos p
    LEFT JOIN itens_pedido i ON i.pedido_id = p.id
    LEFT JOIN produtos pr ON pr.id = i.produto_id
    ORDER BY p.id, i.id
""").fetchall()
pedidos = {}
for r in rows:
    pedido = pedidos.setdefault(r["id"], {"id": r["id"], "usuario_id": r["usuario_id"], "status": r["status"],
                                          "total": r["total"], "criado_em": r["criado_em"], "itens": []})
    if r["produto_id"] is not None:
        pedido["itens"].append({"produto_id": r["produto_id"], "produto_nome": r["produto_nome"],
                                "quantidade": r["quantidade"], "preco_unitario": r["preco_unitario"]})
return list(pedidos.values())
```
**SQLAlchemy:** `db.session.execute(db.select(Task).options(joinedload(Task.user), joinedload(Task.category))).scalars()`;
counts by status: `db.session.execute(db.select(Task.status, func.count()).group_by(Task.status))`.

**Before (JS nested callbacks per enrollment)** → **After**
```js
const rows = await db.all(`
  SELECT c.id AS course_id, c.title, u.name AS student, p.amount, p.status
  FROM courses c
  LEFT JOIN enrollments e ON e.course_id = c.id
  LEFT JOIN users u ON u.id = e.user_id
  LEFT JOIN payments p ON p.enrollment_id = e.id
  ORDER BY c.id, e.id`);
```
Then fold rows into `{ course, revenue, students[] }` in the model, preserving the original response shape.

---

## P11 — Centralized error handling with typed errors
**Before**
```python
def listar_produtos():
    try:
        ...
    except Exception as e:
        return jsonify({"erro": str(e)}), 500   # repeated in every handler, leaks internals
```
**After (Python)**
```python
# src/utils/errors.py
class AppError(Exception):
    status_code = 400
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code

class ValidationError(AppError): status_code = 400
class UnauthorizedError(AppError): status_code = 401
class ForbiddenError(AppError): status_code = 403
class NotFoundError(AppError): status_code = 404
class ConflictError(AppError): status_code = 409

# src/middlewares/error_handler.py
import logging
from flask import jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)
ERROR_KEY = "erro"  # keep the key the original API used ("erro" or "error")

def register_error_handlers(app):
    @app.errorhandler(AppError)
    def handle_app_error(err):
        return jsonify({ERROR_KEY: err.message, "sucesso": False}), err.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        return jsonify({ERROR_KEY: err.description}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        logger.exception("Unhandled error")
        return jsonify({ERROR_KEY: "Erro interno do servidor"}), 500
```
**After (JS)**
```js
// src/middlewares/asyncHandler.js
module.exports = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch(next);

// src/middlewares/errorHandler.js
const { AppError } = require('../utils/errors');
module.exports = (err, req, res, next) => {          // 4 args = Express error middleware
  if (err instanceof AppError) return res.status(err.statusCode).send(err.message);
  console.error('[error]', err);
  return res.status(500).send('Erro interno do servidor');
};
```
Keep the error body format the original API used (plain text vs JSON, `erro` vs `error`).

---

## P12 — Single validation layer
**Before:** the same `if "nome" not in dados` / `len(title) < 3` blocks copied in create and update; `priority < 1`
crashes with 500 when it is a string.
**After (Python)**
```python
# src/utils/validators.py
from src.utils.errors import ValidationError

def require_json(payload):
    if not isinstance(payload, dict) or not payload:
        raise ValidationError("Dados inválidos")
    return payload

def validate_priority(value, minimum=MIN_PRIORITY, maximum=MAX_PRIORITY):
    try:
        priority = int(value)
    except (TypeError, ValueError):
        raise ValidationError("Prioridade inválida")
    if not minimum <= priority <= maximum:
        raise ValidationError(f"Prioridade deve ser entre {minimum} e {maximum}")
    return priority

def validate_task_payload(data, partial=False):
    """Used by both create (partial=False) and update (partial=True)."""
    ...
```
**After (JS)**
```js
function validateCheckout(body = {}) {
  const { usr, eml, pwd, c_id: courseId, card } = body;   // external names preserved
  if (!usr || !eml || !courseId || !card) throw new ValidationError('Bad Request');
  return { name: usr, email: eml, password: pwd, courseId: Number(courseId), cardNumber: String(card) };
}
```

---

## P13 — Replace deprecated APIs
| Before | After |
|---|---|
| `datetime.utcnow()` | `datetime.now(timezone.utc)` — if DB columns are naive, use a helper `utcnow()` returning `datetime.now(timezone.utc).replace(tzinfo=None)` to keep comparisons valid |
| `Task.query.get(task_id)` | `db.session.get(Task, task_id)` |
| `Model.query.get_or_404(id)` | `db.get_or_404(Model, id)` |
| `@app.before_first_request` | run the init inside `create_app()` within `app.app_context()` |
| `new Buffer(x)` | `Buffer.from(x)` |
| `url.parse(u)` | `new URL(u)` |
| `res.send(404)` / `res.json(201, obj)` | `res.sendStatus(404)` / `res.status(201).json(obj)` |
| `require('body-parser').json()` | `express.json()` |
| `var x` | `const x` / `let x` |

**Example (Python)**
```python
# before
created_at = db.Column(db.DateTime, default=datetime.utcnow)
user = User.query.get(user_id)
# after
from src.utils.time import utcnow          # def utcnow(): return datetime.now(timezone.utc).replace(tzinfo=None)
created_at = db.Column(db.DateTime, default=utcnow)
user = db.session.get(User, user_id)
```

---

## P14 — Callbacks → async/await
**Before (JS)**
```js
this.db.get("SELECT * FROM courses WHERE id = ?", [cid], (err, course) => {
  this.db.get("SELECT id FROM users WHERE email = ?", [e], (err, user) => {
    this.db.run("INSERT INTO enrollments ...", [userId, cid], function (err) {
      self.db.run("INSERT INTO payments ...", [this.lastID, ...], function (err) { /* ... */ });
    });
  });
});
```
**After (JS)** — `src/database/connection.js` wraps the driver once
```js
const sqlite3 = require('sqlite3');

function createConnection(filename) {
  const raw = new sqlite3.Database(filename);
  const run = (sql, params = []) => new Promise((resolve, reject) =>
    raw.run(sql, params, function onRun(err) { err ? reject(err) : resolve({ lastID: this.lastID, changes: this.changes }); }));
  const get = (sql, params = []) => new Promise((resolve, reject) =>
    raw.get(sql, params, (err, row) => (err ? reject(err) : resolve(row))));
  const all = (sql, params = []) => new Promise((resolve, reject) =>
    raw.all(sql, params, (err, rows) => (err ? reject(err) : resolve(rows))));
  const exec = (sql) => new Promise((resolve, reject) => raw.exec(sql, (err) => (err ? reject(err) : resolve())));
  return { run, get, all, exec, close: () => new Promise((r) => raw.close(r)) };
}
```
```js
// service
async function checkout(input) {
  const course = await courseModel.findActiveById(input.courseId);
  if (!course) throw new NotFoundError('Curso não encontrado');
  return db.transaction(async () => {
    const userId = (await userModel.findByEmail(input.email))?.id ?? (await userModel.create(input)).id;
    const enrollmentId = await enrollmentModel.create(userId, course.id);
    await paymentModel.create(enrollmentId, course.price, PAYMENT_STATUS.PAID);
    return { enrollmentId };
  });
}
```
Replace manual counters (`pending--`) with a single JOIN (P10) or `await Promise.all(items.map(...))`.

---

## P15 — Readability: constants, naming, logging, dead code, boolean expressions
**Before**
```python
import os, sys, json, datetime          # os/sys/json unused
if p >= 1 and p <= 5:
    return True
return False
print("Produto criado com ID: " + str(id))
```
```js
let u = req.body.usr; let e = req.body.eml; let cc = req.body.card;
let status = cc.startsWith("4") ? "PAID" : "DENIED";
```
**After**
```python
import logging
logger = logging.getLogger(__name__)

MIN_PRIORITY, MAX_PRIORITY = 1, 5

def is_valid_priority(priority):
    return MIN_PRIORITY <= priority <= MAX_PRIORITY

logger.info("Produto criado com ID %s", produto_id)
```
```js
const APPROVED_CARD_PREFIX = '4';            // fake gateway rule, documented
const { usr: name, eml: email, card: cardNumber } = req.body;
const status = cardNumber.startsWith(APPROVED_CARD_PREFIX) ? PAYMENT_STATUS.PAID : PAYMENT_STATUS.DENIED;
```
Also: remove unused imports/functions/dependencies; rename shadowed builtins (`id` → `produto_id`); keep
external payload/response field names unchanged.
