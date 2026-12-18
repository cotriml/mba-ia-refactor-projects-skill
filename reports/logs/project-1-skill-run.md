# Execução da skill — Projeto 1 (code-smells-project)

Execução real em modo headless do Claude Code 2.1.332 (`claude -p`). Saída copiada sem edição de conteúdo.

```
$ cd code-smells-project && claude -p "/refactor-arch ../reports/audit-project-1.md"
```

## Fase 1 — saída

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3 (version not pinned; local runtime 3.13.7)
Framework:     Flask 3.1.1
Dependencies:  flask==3.1.1, flask-cors==5.0.1 (+ sqlite3 from the standard library)
Domain:        Online store / e-commerce API (produtos, usuários, pedidos, itens de pedido, relatório de vendas)
Architecture:  Flat pseudo-layered — files are named app/controllers/models, but models.py mixes SQL, serialization and the discount rule for 4 domains; controllers.py holds validation, notifications and raw SQL; app.py holds config, routing and admin handlers with SQL
Source files:  4 files analyzed (~780 lines)
DB tables:     produtos, usuarios, pedidos, itens_pedido (no foreign keys)
Run command:   python app.py (port 5000)
Endpoints:     19 routes
  GET    /                                 -> app.py:33
  GET    /produtos                         -> controllers.py:5
  GET    /produtos/busca                   -> controllers.py:111
  GET    /produtos/<int:id>                -> controllers.py:14
  POST   /produtos                         -> controllers.py:24
  PUT    /produtos/<int:id>                -> controllers.py:64
  DELETE /produtos/<int:id>                -> controllers.py:98
  GET    /usuarios                         -> controllers.py:128
  GET    /usuarios/<int:id>                -> controllers.py:136
  POST   /usuarios                         -> controllers.py:146
  POST   /login                            -> controllers.py:167
  POST   /pedidos                          -> controllers.py:188
  GET    /pedidos                          -> controllers.py:229
  GET    /pedidos/usuario/<int:usuario_id> -> controllers.py:222
  PUT    /pedidos/<int:pedido_id>/status   -> controllers.py:237
  GET    /relatorios/vendas                -> controllers.py:257
  GET    /health                           -> controllers.py:264
  POST   /admin/reset-db                   -> app.py:48
  POST   /admin/query                      -> app.py:60
================================
```

## Fase 2 — saída final do turno (relatório completo em [../audit-project-1.md](../audit-project-1.md))


I've saved the report to `/home/cotriml/mba-ia-refactor-projects-skill/reports/audit-project-1.md`. That is the only file changed so far.

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]

## Confirmação humana

```
$ claude -p "y" --resume <session-id>
```

## Fase 3 — saída

```
================================
PHASE 3: REFACTORING COMPLETE
================================
## New Project Structure
code-smells-project/
├── app.py                          # entry point shim: load_settings() + create_app(); `python app.py` still works
├── .env.example                    # documented env keys (SECRET_KEY, ADMIN_TOKEN, APP_PORT, CORS_ORIGINS…)
├── requirements.txt                # unchanged (flask, flask-cors): no new dependencies
└── src/
    ├── app.py                      # composition root: create_app() wires config → DB → models → services → controllers → views
    ├── config/settings.py          # env-driven Settings, safe defaults, no secret literals
    ├── database.py                 # per-request sqlite connection (flask.g), schema with FKs, hashed seed
    ├── models/                     # M: data access (parameterized SQL) + entity rules/constants
    │   ├── produto_model.py        #   CRUD, search, soft delete, CATEGORIAS_VALIDAS / NOME_MIN/MAX
    │   ├── usuario_model.py        #   public serializer (no senha), auth + legacy password upgrade
    │   ├── pedido_model.py         #   atomic order creation, JOIN listing, GROUP BY summary, STATUS_*
    │   └── sistema_model.py        #   health counts, reset, read-only SELECT
    ├── services/                   # M: cross-entity use cases
    │   ├── pedido_service.py       #   order creation/status + notifications
    │   ├── relatorio_service.py    #   discount brackets (FAIXAS_DESCONTO)
    │   └── notificacao_service.py  #   e-mail/SMS/push simulation via logging
    ├── controllers/                # C: parse → validate → model/service → response (thin, typed errors)
    ├── views/                      # V: Blueprints, route tables only (same paths/methods)
    ├── middlewares/                # error_handler.py (centralized), auth.py (require_admin)
    └── utils/                      # errors.py, validators.py, security.py (password hashing)

## Findings Addressed
  ✓ [CRITICAL] Hardcoded credentials (AP01) — SECRET_KEY/flags read from env (random key when unset); secret removed from /health; seed admin password comes from SEED_ADMIN_PASSWORD or is random. The two demo customer passwords stay as documented sample data, stored hashed.
  ✓ [CRITICAL] SQL injection (AP02) — every query uses `?` placeholders; search built from fixed fragments plus a params list; reset uses a fixed table whitelist.
  ✓ [CRITICAL] God File (AP03) — models.py/controllers.py/app.py split into models/services/controllers/views per domain; old files deleted.
  ✓ [CRITICAL] Insecure password storage (AP04) — werkzeug scrypt hashing on create/seed; legacy plaintext rows verified once and re-hashed on login (tested).
  ✓ [CRITICAL] Sensitive data exposure (AP05) — user serializers no longer include senha; /health has no secret_key/db_path/debug; logs record user ids, not e-mails.
  ✓ [CRITICAL] Unprotected admin endpoints (AP06) — /admin/* require X-Admin-Token (403 when ADMIN_TOKEN is unset); /admin/query only runs one SELECT under PRAGMA query_only.
  ⚠ [CRITICAL] AP06 (rest of API) — /relatorios/vendas and DELETE /produtos/<id> stay public: pending, needs an authentication feature (P06 scope rule).
  ✓ [HIGH] Fat controllers (AP07) — validation in validators.py, status rules/constants in pedido_model, discount in RelatorioService, notifications in NotificacaoService. Cancelling still only notifies "Devolver estoque" and does not restock, as before.
  ✓ [HIGH] Global mutable state (AP08) — module-level connection replaced by per-request connection in flask.g, closed on teardown.
  ✓ [HIGH] Tight coupling (AP09) — create_app() composition root injects get_db → models → services → controllers; no SQL in controllers/views.
  ✓ [HIGH] Missing transactions/integrity (AP10) — order + items + stock in one `with db:` transaction with a conditional stock decrement (rollback tested); FKs + PRAGMA foreign_keys; product delete is a soft delete.
  ✓ [HIGH] Insecure runtime config (AP11) — debug off by default, bind 127.0.0.1, CORS limited to CORS_ORIGINS.
  ✓ [MEDIUM] N+1 queries (AP12) — order listings use a single JOIN; report uses one aggregate query; order creation reads each product once.
  ✓ [MEDIUM] Input validation (AP13) — one validator per payload; create and update share validar_produto; type/quantity/e-mail/duplicate checks.
  ✓ [MEDIUM] Duplicated code (AP14) — single produto_to_dict/usuario_to_dict; a single PedidoModel.listar(usuario_id=None).
  ✓ [MEDIUM] Broad exception handling (AP15) — 17 try/except blocks replaced by typed errors + central handler; unexpected errors give a generic 500 and are logged.
  ✓ [LOW] Magic numbers (AP18) — named constants (FAIXAS_DESCONTO, CATEGORIAS_VALIDAS, STATUS_*, NOME_*_LEN); port/version from config.
  ✓ [LOW] Poor naming (AP19) — `id` → produto_id/usuario_id/novo_id; cursor2/cursor3 gone.
  ✓ [LOW] Unused imports/dead code (AP20) — `os`/`sqlite3` unused imports and `SELECT 1` removed (AST scan: 0 unused imports).
  ✓ [LOW] print as logging (AP21) — `logging` module everywhere.
  ✓ [LOW] Verbose conditionals (AP22) — guard clauses via typed errors; redundant `len(itens) == 0` removed.

## Behavior Changes (intentional)
  - GET /usuarios, GET /usuarios/<id>: `senha` field removed from user objects (AP05).
  - GET /health: `secret_key`, `db_path` and `debug` keys removed (AP01/AP05).
  - POST /admin/reset-db, POST /admin/query: 403 without a valid X-Admin-Token; /admin/query rejects non-SELECT/multi-statement SQL with 400 (AP06).
  - POST /login: SQL-injection payloads now get 401 instead of logging in as admin (AP02).
  - Invalid input now gets 400 instead of 500 (wrong types, empty/non-JSON body, invalid price filter, item without produto_id).
  - POST /produtos: names containing apostrophes now succeed (201) instead of a 500 SQL error. GET /produtos/busca?q=' returns real matches.
  - POST /pedidos: quantidade ≤ 0 and nonexistent usuario_id now get 400 (previously negative quantities increased stock / created orphan orders).
  - POST /usuarios: invalid e-mail gets 400; duplicate e-mail gets 409.
  - DELETE /produtos/<id>: soft delete (ativo=0). Same 200/404 responses, but existing orders show the real product name instead of "Desconhecido".
  - Runtime: binds 127.0.0.1 with debug off; port via APP_PORT/APP_HOST (default 5000), because PORT=8080 is set globally in this environment; CORS restricted by default.

## Validation
  ✓ Application boots without errors (`python app.py`: clean log, port 5000, debug off; also booted with DATABASE_PATH/ADMIN_TOKEN overrides)
  ✓ All endpoints respond correctly (19/19 endpoints exercised; 45/59 requests identical in status + top-level keys; the other 14 are exactly the intentional changes above, and seeded data and report values match). Extra checks pass: legacy password upgrade, oversell rollback, generic 500, CORS, admin guard.
  ✓ Zero anti-patterns remaining from the audit (re-ran AP01/02/05/08/09/11/12/15/16/18/19/20/21 greps; the only hits are false positives: an error-message string, SQL `id = ?` columns, and the whitelisted `DELETE FROM {tabela}`)
================================
```

- **Files outside my changes:** `git status` shows `.claude/skills/refactor-arch/SKILL.md`, `mvc-guidelines.md` and `refactoring-playbook.md` as modified. I didn't edit them, so I left them untouched.
- **Commits:** none yet. The changes are only in the working tree on `feat/refactor-arch-skill`.
- **Files kept:** the audit report is at `/home/cotriml/mba-ia-refactor-projects-skill/reports/audit-project-1.md`. The baseline, the post-refactor run and the smoke-test script are in `/tmp/claude-1000/-home-cotriml-mba-ia-refactor-projects-skill-code-smells-project/03483aab-62d4-4e6d-8f7c-a4b13c05e47c/scratchpad/`. I deleted every DB file I created.
