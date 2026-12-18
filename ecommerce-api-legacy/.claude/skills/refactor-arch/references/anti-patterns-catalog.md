# Anti-Patterns Catalog (Phase 2)

Each entry has: **ID**, **severity**, **what it is**, **detection signals** (greps + what to look for when
reading), **why it matters**, and the **playbook pattern** that fixes it (see `refactoring-playbook.md`).

Grep patterns are starting points, not proof: always open the file and confirm the hit before reporting it.
Search with `grep -rnE '<pattern>' --include='*.py' --include='*.js' --include='*.ts' .` excluding
dependency folders.

## Severity scale (MVC + SOLID)

| Severity | Meaning |
|---|---|
| **CRITICAL** | Serious architecture or security flaw: exposes sensitive data, allows injection/arbitrary execution, or completely violates separation of concerns (God Class with DB + business + routing). |
| **HIGH** | Strong MVC/SOLID violation that makes maintenance and testing very hard: business logic in controllers/routes, tight coupling without DI, global mutable state, missing transactional integrity. |
| **MEDIUM** | Standardization problems, duplication, moderate performance bottlenecks: N+1 queries, missing validation, broad exception handling, deprecated APIs. |
| **LOW** | Readability: bad naming, magic numbers, dead code/unused imports, `print` logging, verbose conditionals. |

## Summary table

| ID | Anti-pattern | Severity |
|---|---|---|
| AP01 | Hardcoded credentials / secrets | CRITICAL |
| AP02 | SQL / query injection | CRITICAL |
| AP03 | God Class / God File (no separation of concerns) | CRITICAL |
| AP04 | Insecure password storage (plaintext, MD5/SHA1, homemade crypto) | CRITICAL |
| AP05 | Sensitive data exposure (responses / logs) | CRITICAL |
| AP06 | Unprotected administrative / destructive endpoints | CRITICAL |
| AP07 | Business logic in controllers / routes (Fat Controller) | HIGH |
| AP08 | Global mutable state | HIGH |
| AP09 | Tight coupling / no dependency injection | HIGH |
| AP10 | Missing transaction / referential integrity in multi-step writes | HIGH |
| AP11 | Insecure runtime configuration (debug mode, open CORS, fake auth tokens) | HIGH |
| AP12 | N+1 queries / query-per-aggregate | MEDIUM |
| AP13 | Missing or duplicated input validation | MEDIUM |
| AP14 | Duplicated code (serialization, rules, helpers ignored) | MEDIUM |
| AP15 | Broad / silent exception handling, error details leaked | MEDIUM |
| AP16 | Deprecated / obsolete APIs | MEDIUM |
| AP17 | Callback hell / pyramid of doom | MEDIUM |
| AP18 | Magic numbers / magic strings | LOW |
| AP19 | Poor naming | LOW |
| AP20 | Unused imports, dead code, unused dependencies | LOW |
| AP21 | `print`/`console.log` used as logging | LOW |
| AP22 | Verbose / nested conditionals returning booleans | LOW |

---

## CRITICAL

### AP01 — Hardcoded credentials / secrets
**What:** Secret keys, DB passwords, API/payment keys, SMTP passwords written as literals in source code.
**Detection signals:**
- `grep -rnEi "(secret|password|passwd|pwd|pass|api_?key|token|private_?key|gateway_?key|smtp)[\"']?\s*[:=]\s*[\"'][^\"']+[\"']"`
- `app.config['SECRET_KEY'] = '...'`, `SQLALCHEMY_DATABASE_URI` with `user:pass@`, `pk_live_`, `sk_live_`
- config objects/dicts (`const config = { dbPass: "..." }`), service constructors (`self.email_password = '...'`)
- secrets echoed back in endpoints (e.g. a `/health` that returns `secret_key`) — report also under AP05
**Why:** anyone with repo access gets production secrets; rotation requires a deploy.
**Fix:** P01 (config module reading environment variables, `.env.example`, no secret in code).

### AP02 — SQL / query injection
**What:** Queries built by concatenating or interpolating user-controlled values.
**Detection signals:**
- Python: `execute\(\s*["'].*["']\s*\+`, `execute\(f["']`, `"... WHERE id = " + str(`, `%` formatting inside SQL, `.format(` inside SQL
- JS: template literals with `${` inside `db.run/get/all/query(`, `"..." + req.` inside SQL
- Dynamic `LIKE '%" + termo + "%'`, `ORDER BY " + field`
- ORM raw text: `text(f"...")`, `.raw(` with interpolation
**Why:** attacker can read/modify/delete any data or bypass login (`' OR '1'='1`).
**Fix:** P02 (parameterized queries / ORM bindings; whitelist for identifiers).

### AP03 — God Class / God File
**What:** One class or file concentrates routing + HTTP handling + business rules + data access (+ config/DB
bootstrap), or one "models" file holds SQL, validation and formatting for several unrelated domains.
**Detection signals:**
- A single file/class tagged ROUTING + DATA + BUSINESS in the Phase 1 architecture map
- Class named `*Manager`, `*Helper`, `App*` with methods `initDb`, `setupRoutes`, payment logic
- Files > ~300 lines covering ≥ 3 domains (e.g. products + users + orders + reports)
- Route handlers that open DB cursors and also compute business rules
**Why:** impossible to test in isolation; every change risks everything (violates SRP).
**Fix:** P03 (split into models / controllers / views per domain), P07.

### AP04 — Insecure password storage
**What:** Passwords stored in plaintext, hashed with fast/broken hashes (MD5, SHA1, unsalted SHA256) or with
homemade "crypto" (base64 loops, reversible encodings).
**Detection signals:**
- `hashlib.md5(`, `hashlib.sha1(`, `createHash('md5'|'sha1')`
- `INSERT INTO users ... senha/password` with the raw request value; seeds with literal passwords inserted as-is
- comparisons `WHERE email = ? AND senha = ?` (plaintext compare in SQL)
- functions like `badCrypto`, `encode`, `Buffer.from(pwd).toString('base64')`
**Why:** a DB leak exposes every user's password; MD5/base64 are reversible in seconds.
**Fix:** P04 (salted adaptive hash — `werkzeug.security`, `bcrypt`, Node `crypto.scrypt` — with transparent upgrade of legacy hashes on login).

### AP05 — Sensitive data exposure
**What:** Passwords/hashes, secrets, card numbers or internal config returned in API responses or written to logs.
**Detection signals:**
- serializers / `to_dict()` / row→dict mappings that include `password`, `senha`, `pass`, `hash`
- `SELECT *` from users returned directly to the client
- `console.log`/`print` with card numbers, passwords, keys (`Processando cartão ${cc}`)
- health/debug endpoints returning `secret_key`, `db_path`, `debug` flags
**Why:** credential leakage, PCI-DSS/LGPD violations.
**Fix:** P05 (explicit public serializers, masking, remove secrets from responses/logs).

### AP06 — Unprotected administrative / destructive endpoints
**What:** Endpoints that execute arbitrary SQL, reset the database, delete users or expose financial reports
without any authentication/authorization.
**Detection signals:**
- routes under `/admin`, `/reset`, `/query`, `/debug`, `financial-report` with no auth check
- `cursor.execute(query)` where `query` comes from the request body
- `DELETE` routes with no ownership/role check
**Why:** remote data destruction / arbitrary query execution by anyone.
**Fix:** P06 (remove or guard with an admin token/role check from config; never execute client SQL).

## HIGH

### AP07 — Business logic in controllers / routes (Fat Controller)
**What:** Route handlers or controllers compute prices, discounts, stock, overdue status, statistics, payment
approval, notification side effects, instead of delegating to models/services.
**Detection signals:**
- handler bodies > ~30 lines; loops computing aggregates inside handlers
- discount/threshold rules (`if faturamento > 10000`), status machines, `is overdue` logic in routes
- notification side effects (`print("ENVIANDO EMAIL...")`, SMTP calls) inside request handlers
- validation helpers / domain methods that exist (e.g. `process_task_data`, `Task.is_overdue`) but routes re-implement them inline
**Why:** rules can't be reused or unit-tested; controllers change for many reasons (SRP).
**Fix:** P07 (move rules to model/service methods; controller only orchestrates).

### AP08 — Global mutable state
**What:** Module-level mutable variables shared across requests: a global DB connection created lazily with
`global`, module-level caches/dicts, counters, singletons mutated by handlers.
**Detection signals:**
- Python: `global <name>` inside functions; module-level `db_connection = None`; `check_same_thread=False`
- JS: top-level `let cache = {}`, `let totalRevenue = 0` mutated by functions; exported mutable objects
- in-memory lists in service instances used as persistence (`self.notifications = []`)
**Why:** race conditions, hidden coupling, impossible to isolate in tests, data lost/mixed between requests.
**Fix:** P08 (app-scoped resources via factory/DI, per-request connections, explicit cache objects).

### AP09 — Tight coupling / no dependency injection
**What:** Controllers/handlers import and call the DB module directly, instantiate collaborators inline,
or the whole app is wired by a class that builds its own dependencies (`this.db = new sqlite3.Database()`).
**Detection signals:**
- controllers importing `database`/`get_db` and running SQL
- `new X()` / `X()` of infrastructure inside handlers or constructors without parameters
- no app factory (`create_app`) / composition root; routes registered as a side effect of importing modules
**Why:** cannot swap the DB for tests, cannot reuse components (violates DIP).
**Fix:** P08 + P03 (composition root, constructor/function injection).

### AP10 — Missing transaction / referential integrity
**What:** Multi-step writes (order + items + stock; user + enrollment + payment) without a transaction;
deletes that leave orphans (enrollments/payments after user delete); validation done in one loop and writes
in another without atomicity.
**Detection signals:**
- several `INSERT/UPDATE` in sequence with a single (or no) `commit` and no rollback on error
- early `return` in the middle of a write sequence
- `DELETE FROM users` without touching dependent tables / no `ON DELETE CASCADE`
- messages like "matrículas e pagamentos ficaram sujos no banco"
**Why:** partial writes corrupt data (stock decremented without order, payment without enrollment).
**Fix:** P09 (transaction boundary in model/service, rollback on error, cascade/cleanup).

### AP11 — Insecure runtime configuration
**What:** `debug=True` hardcoded (Werkzeug debugger = remote code execution), binding `0.0.0.0` by default,
`CORS(app)` allowing every origin, fake auth tokens (`'fake-jwt-token-' + id`).
**Detection signals:** `debug=True`, `app.config["DEBUG"] = True`, `app.run(host="0.0.0.0"`, `CORS(app)` with
no `origins`, `cors()` with no options, string-concatenated tokens.
**Why:** production exposure of debugger/stack traces, CSRF-like abuse, trivially forgeable sessions.
**Fix:** P01 (flags from env, safe defaults), P06.

## MEDIUM

### AP12 — N+1 queries / query-per-aggregate
**What:** A query inside a loop over the results of another query; one `COUNT` query per status/priority
instead of a single `GROUP BY`.
**Detection signals:**
- `for row in rows:` followed by `cursor.execute(` / `Model.query.get(` / `db.get(` inside the loop body
- `forEach(... => db.all/get(` nested callbacks
- lazy relationship access in a loop (`len(u.tasks)`, `t.user.name`) without eager loading
- sequences of `.filter_by(status='x').count()` for each value
**Why:** request latency grows linearly with data; DB load explodes.
**Fix:** P10 (JOIN / `IN` batch / eager loading `joinedload`/`selectinload` / `GROUP BY`).

### AP13 — Missing or duplicated input validation
**What:** Request payloads used without type/range checks (e.g. `priority < 1` with a string → crash 500),
missing validation for required fields, validation logic copy-pasted between create/update.
**Detection signals:** `request.get_json()`/`req.body` used directly; `int(` without try; same `if len(x) < 3`
blocks in several handlers; validation helpers defined but unused; `if not dados` missing before `.get(`.
**Why:** 500 errors on bad input, inconsistent rules, data corruption.
**Fix:** P12 (one validation function/schema per payload, reused by create/update).

### AP14 — Duplicated code
**What:** Same row→dict mapping, same business rule (e.g. "is overdue") or same query repeated in several places,
or utility functions that exist but are re-implemented inline.
**Detection signals:** identical blocks ≥ 5 lines in 2+ places; dict literals with the same keys repeated;
`to_dict()` exists but handlers build the dict by hand.
**Why:** fixes must be applied N times; divergence bugs.
**Fix:** P07 + P05 (single serializer / domain method).

### AP15 — Broad / silent exception handling, leaked error details
**What:** bare `except:`, `except Exception` returning `str(e)` to the client, errors swallowed
(`(err) => {}` ignoring `err`), try/except duplicated in every handler instead of a central handler.
**Detection signals:** `except:`, `except Exception as e:` + `jsonify({"erro": str(e)})`, callbacks ignoring
`err`, `catch (e) {}`.
**Why:** hides bugs, leaks internals (SQL, paths) to attackers, inconsistent error format.
**Fix:** P11 (custom exceptions + centralized error-handling middleware).

### AP16 — Deprecated / obsolete APIs
**What:** Use of APIs that are deprecated or removed in current versions of the language/framework. Always
report the modern replacement.

| Stack | Deprecated usage (detection) | Modern replacement |
|---|---|---|
| Python ≥ 3.12 | `datetime.utcnow()`, `datetime.utcfromtimestamp()` | `datetime.now(timezone.utc)`, `datetime.fromtimestamp(ts, timezone.utc)` |
| SQLAlchemy 2.x / Flask-SQLAlchemy 3.x | `Model.query.get(id)` (legacy Query API) | `db.session.get(Model, id)` |
| SQLAlchemy 2.x | `Model.query.filter(...).all()` style (legacy, still works) | `db.session.execute(db.select(Model).where(...)).scalars()` (mention as LOW-risk modernization) |
| Flask ≥ 2.3 | `@app.before_first_request`, `flask.json.JSONEncoder`, `app.json_encoder`, `flask._app_ctx_stack`, `flask.escape`/`flask.Markup` | app factory init / `app.json` provider / `g` / `markupsafe` |
| Werkzeug ≥ 3 | `werkzeug.urls.url_quote`, `url_parse` | `urllib.parse` |
| Python | `pkg_resources`, `imp`, `distutils`, `asyncio.get_event_loop()` outside loop, `logging.warn` | `importlib.metadata/resources`, `importlib`, `setuptools`, `asyncio.run`, `logging.warning` |
| Node.js | `new Buffer(`, `url.parse(`, `fs.exists(`, `require('querystring')`, `crypto.createCipher(` | `Buffer.from/alloc`, `new URL()`, `fs.existsSync`/`fs.promises.access`, `URLSearchParams`, `crypto.createCipheriv` |
| Express 4→5 | `req.param()`, `res.send(status)`, `res.json(status, obj)`, `app.del(`, `body-parser` package when `express.json()` exists | `req.params/query/body`, `res.sendStatus`, `res.status().json()`, `app.delete`, `express.json()` |
| JS (general) | `var`, callback-only DB APIs where promise APIs exist, `arguments` object | `const/let`, `async/await` (promisified driver), rest params |

**Why:** removed in the next upgrade → runtime breakage; often semantic bugs (naive vs aware datetimes).
**Fix:** P13.
> If no deprecated API is found, state in the report: "AP16 checked — no deprecated API usage found".

### AP17 — Callback hell / pyramid of doom
**What:** 4+ levels of nested callbacks; manual counters (`pending--; if (pending === 0) res.json()`) to
join async work; errors ignored in inner callbacks; `const self = this` juggling.
**Detection signals:** indentation depth ≥ 5 inside a handler; `function(err` nested 3+ times; manual counters.
**Why:** unreadable, error paths lost, response may never be sent (request hangs) or sent twice.
**Fix:** P14 (promisify driver + `async/await`, `Promise.all`).

## LOW

### AP18 — Magic numbers / magic strings
**What:** Unexplained literals for business rules: thresholds (`10000`, `0.1`), status lists repeated as
literals, port numbers, lengths (`< 3`, `> 200`), iteration counts (`10000`), card prefix rules (`startsWith("4")`).
**Detection signals:** numeric literals in conditions; status/role lists declared inline in several places
while constants exist elsewhere unused.
**Fix:** P15 (named constants / enums in the model or config).

### AP19 — Poor naming
**What:** Single-letter or cryptic names for domain data (`u, e, p, cid, cc`, `usr/eml/pwd` locals),
misleading names (`badCrypto`, `AppManager`, `utils` holding config), shadowing builtins (`id`, `type`).
**Fix:** P15 (intention-revealing names; keep external payload field names unchanged — rename only internals).

### AP20 — Unused imports, dead code, unused dependencies
**What:** Imports never referenced (`import os, sys, json`), unused functions/constants, dependencies
declared in the manifest but never imported (e.g. `marshmallow`, `requests`), exported-but-unused values.
**Detection signals:** for each imported name, grep its usage in the same file; for each manifest dep, grep imports.
**Fix:** P15 (remove; or use the dependency if it solves a real finding).

### AP21 — `print` / `console.log` as logging
**What:** `print(...)`/`console.log(...)` for operational logs and fake notifications.
**Fix:** P15 (`logging` / a logger module with levels; never log secrets).

### AP22 — Verbose / nested conditionals returning booleans
**What:** `if x: return True else: return False`; 3-level nested `if` that could be one boolean expression.
**Fix:** P15 (return the boolean expression; guard clauses).

---

## Reporting rules

- One finding per anti-pattern ID; list **all** locations of that ID inside the finding.
- A location is `path/relative/to/project:line` or `path:start-end`. Verify every line number by re-reading.
- If the same code exhibits two anti-patterns (e.g. God Class + SQL injection), report both.
- If you found fewer than 5 findings, do a second, slower pass over every catalog entry (especially
  MEDIUM/LOW) before concluding — legacy projects almost always have more. Never invent findings to reach a count.
