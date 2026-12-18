# Project Analysis Heuristics (Phase 1)

Goal: build an accurate, evidence-based picture of the target project **without modifying anything**.

## 1. Source file inventory

Exclude from every count and search:
`.git/ .claude/ node_modules/ .venv/ venv/ env/ __pycache__/ dist/ build/ target/ coverage/ .next/ vendor/`,
lock files (`package-lock.json`, `yarn.lock`, `poetry.lock`, `Pipfile.lock`), databases (`*.db`, `*.sqlite`),
binaries, images.

Useful commands (adapt to the shell):

```bash
# list source files
find . -type f \( -name '*.py' -o -name '*.js' -o -name '*.ts' -o -name '*.mjs' -o -name '*.cjs' \
  -o -name '*.java' -o -name '*.go' -o -name '*.rb' -o -name '*.php' -o -name '*.cs' \) \
  -not -path '*/node_modules/*' -not -path '*/.venv/*' -not -path '*/venv/*' -not -path '*/.git/*' \
  -not -path '*/.claude/*' -not -path '*/__pycache__/*'
# line counts
wc -l <files>
```

Count **source files** (code) separately from config/docs (`README.md`, `api.http`, manifests). Report the
source-file count in the summary; empty `__init__.py` files count as source files but say so if relevant.

## 2. Language detection

| Signal | Language |
|---|---|
| `*.py`, `requirements.txt`, `pyproject.toml`, `setup.py`, `Pipfile` | Python |
| `*.js`/`*.mjs`/`*.cjs` + `package.json` | JavaScript (Node.js) |
| `*.ts` + `tsconfig.json` | TypeScript |
| `pom.xml`, `build.gradle`, `*.java` | Java |
| `go.mod`, `*.go` | Go |
| `Gemfile`, `*.rb` | Ruby |
| `composer.json`, `*.php` | PHP |
| `*.csproj`, `*.cs` | C# |

Report the runtime version if pinned (`.python-version`, `.nvmrc`, `engines` in `package.json`,
`python_requires`), otherwise report the language only.

## 3. Framework detection

Read the manifest first, then confirm with imports in the code.

| Manifest entry | Import / code signal | Framework |
|---|---|---|
| `flask` | `from flask import Flask`, `Flask(__name__)`, `@app.route`, `Blueprint` | Flask |
| `django` | `settings.py`, `urls.py`, `manage.py` | Django |
| `fastapi` | `FastAPI()`, `@app.get` | FastAPI |
| `express` | `require('express')`, `express()`, `app.get(`, `express.Router()` | Express |
| `fastify` / `koa` / `@nestjs/core` | `fastify()`, `new Koa()`, `@Controller()` | Fastify / Koa / NestJS |
| `spring-boot-starter-web` | `@RestController` | Spring Boot |
| `gin-gonic/gin` | `gin.Default()` | Gin |
| `rails` | `config/routes.rb` | Rails |
| `laravel/framework` | `routes/web.php` | Laravel |

Version: take it from the manifest (`flask==3.1.1` → Flask 3.1.1; `"express": "^4.18.2"` → Express 4.x).
List the remaining runtime dependencies (e.g. `flask-cors`, `flask-sqlalchemy`, `sqlite3`, `marshmallow`)
and note **declared-but-unused** dependencies (manifest entry without any import) — that is a finding.

## 4. Database / data access detection

| Signal | Technology |
|---|---|
| `import sqlite3`, `sqlite3.connect(`, `require('sqlite3')`, `new sqlite3.Database(` | SQLite, raw driver |
| `':memory:'` | SQLite in-memory (data lost on restart) |
| `flask_sqlalchemy`, `db.Model`, `db.Column` | SQLAlchemy ORM (Flask-SQLAlchemy) |
| `SQLALCHEMY_DATABASE_URI` | ORM connection string (check for hardcoded credentials) |
| `mongoose`, `pymongo` | MongoDB |
| `pg`, `psycopg2`, `mysql2`, `PyMySQL` | PostgreSQL / MySQL raw driver |
| `sequelize`, `typeorm`, `prisma`, `knex` | Node ORM / query builder |

Tables/entities: collect from `CREATE TABLE <name>` statements, `__tablename__ = '<name>'`, ORM model
classes, migrations or schema files. Note relationships (FKs, `relationship(`, `backref`) and whether
cascades are defined.

## 5. Domain inference

Combine table names + route prefixes + entity names and describe the business in one line, e.g.:

- `produtos, pedidos, itens_pedido, usuarios` + `/produtos`, `/pedidos` → "E-commerce API (produtos, pedidos, usuários)"
- `courses, enrollments, payments` + `/api/checkout` → "LMS (cursos online) com fluxo de checkout/pagamento"
- `tasks, users, categories` + `/tasks`, `/reports` → "Task Manager API (tarefas, usuários, categorias, relatórios)"

## 6. Architecture mapping

For each source file, tag the responsibilities it holds:

| Tag | Signals |
|---|---|
| ROUTING | `@app.route`, `add_url_rule`, `Blueprint`, `app.get/post(`, `router.` |
| HTTP | `request.`, `req.body`, `res.status`, `jsonify` |
| BUSINESS | calculations, status transitions, discount rules, validation rules, notifications |
| DATA | SQL strings, `cursor.execute`, `db.run/get/all`, ORM queries (`Model.query`, `session.`) |
| SCHEMA | `CREATE TABLE`, ORM model classes |
| CONFIG | secrets, ports, connection strings, `app.config[...]` |
| BOOT | app creation, `listen`, `app.run` |
| UTIL | generic helpers |

Classify the overall architecture:

| Style | Typical evidence |
|---|---|
| **Monolith / God Class** | One file/class tagged ROUTING + DATA + BUSINESS (+ CONFIG); e.g. a `Manager` class that creates the DB, defines routes and processes payments |
| **Flat pseudo-layered** | Files named `models.py` / `controllers.py` exist but `models` holds SQL + business + formatting for several domains and `controllers` holds validation + business + side effects |
| **Partially layered** | Folders `models/ routes/ services/ utils/` exist, but routes hold business logic and queries, services are unused or bypassed, helpers are duplicated inline |
| **Layered (MVC-ish)** | Routes only delegate; business in models/services; data access isolated; config centralized |

Write the one-line justification with concrete evidence ("AppManager.js holds DB init, routes and payment
logic in one class").

## 7. Endpoint inventory and run command

- Python/Flask: grep `@.*\.route\(`, `add_url_rule\(`, `Blueprint\(`; note `url_prefix` from
  `register_blueprint`. Methods default to `GET` when `methods=` is absent.
- Express: grep `\.(get|post|put|patch|delete)\(['"]`, `Router()`, `app.use\(['"]/` prefixes.
- Run command: README "how to run", `package.json` `scripts.start`, `if __name__ == "__main__"` blocks,
  `app.run(port=...)`, `app.listen(<port>)`, `PORT` env usage.
- Note pre-boot steps (seed scripts, migrations) and whether the DB is auto-created.

## 8. Phase 1 output checklist

Before printing the summary, verify:
- [ ] Language and framework confirmed by both manifest and imports
- [ ] File count = number of files actually listed (not a guess)
- [ ] Every route in the code appears in the endpoint inventory
- [ ] Domain sentence mentions the main entities
