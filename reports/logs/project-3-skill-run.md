# Execução da skill — Projeto 3 (task-manager-api)

Execução real em modo headless do Claude Code 2.1.332 (`claude -p`). Saída copiada sem edição de conteúdo.

```
$ cd task-manager-api && claude -p "/refactor-arch ../reports/audit-project-3.md"
```

## Fase 1 — saída

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.13 (.venv)
Framework:     Flask 3.0.0
Dependencies:  flask-sqlalchemy 3.1.1, flask-cors 4.0.0, marshmallow 3.20.1 (unused), requests 2.31.0 (unused), python-dotenv 1.0.0 (unused)
Domain:        Task Manager API (tarefas, usuários, categorias, relatórios de produtividade)
Architecture:  Partially layered — models/ routes/ services/ utils/ exist, but routes hold validation, business rules (overdue, stats) and direct ORM access; services/ and utils/ are unused
Source files:  15 files analyzed (~1158 lines; 3 empty __init__.py)
DB tables:     tasks, users, categories (SQLite via Flask-SQLAlchemy, tasks.user_id → users, tasks.category_id → categories)
Run command:   python seed.py && python app.py (port 5000)
Endpoints:     22 routes
  GET    /health                    -> app.py:22
  GET    /                          -> app.py:26
  GET    /tasks                     -> routes/task_routes.py:11
  GET    /tasks/<id>                -> routes/task_routes.py:65
  POST   /tasks                     -> routes/task_routes.py:85
  PUT    /tasks/<id>                -> routes/task_routes.py:156
  DELETE /tasks/<id>                -> routes/task_routes.py:225
  GET    /tasks/search              -> routes/task_routes.py:240
  GET    /tasks/stats               -> routes/task_routes.py:273
  GET    /users                     -> routes/user_routes.py:10
  GET    /users/<id>                -> routes/user_routes.py:27
  POST   /users                     -> routes/user_routes.py:42
  PUT    /users/<id>                -> routes/user_routes.py:92
  DELETE /users/<id>                -> routes/user_routes.py:134
  GET    /users/<id>/tasks          -> routes/user_routes.py:153
  POST   /login                     -> routes/user_routes.py:185
  GET    /reports/summary           -> routes/report_routes.py:12
  GET    /reports/user/<id>         -> routes/report_routes.py:103
  GET    /categories                -> routes/report_routes.py:157
  POST   /categories                -> routes/report_routes.py:167
  PUT    /categories/<id>           -> routes/report_routes.py:190
  DELETE /categories/<id>           -> routes/report_routes.py:211
================================
```

## Fase 2 — saída final do turno (relatório completo em [../audit-project-3.md](../audit-project-3.md))



The most serious problems:
- **Password hashes leak:** they are stored as unsalted MD5, and four endpoints return them (`/users/<id>`, `POST /users`, `PUT /users/<id>`, `/login`).
- **No auth at all:** anyone can delete users, tasks or categories, or make themselves admin through the `role` field.
- **Unsafe settings:** the server runs with `debug=True` on `0.0.0.0`, and the secret key and SMTP password are written into the code.
- **No SQL injection:** I checked for it, but all queries go through the ORM.

Before you answer, one decision matters: fixing AP06 (no auth) means adding an admin check to the delete and role-change endpoints. Requests without that check will start being rejected, so the API's behaviour changes. If you'd rather keep the API exactly as it is, say so and I'll leave AP06 out of the refactor.

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]

## Confirmação humana

```
$ claude -p "y — keep the API contract exactly as it is: follow the P06 scope rule in the playbook (do not add authentication to endpoints that are public today; report AP06 as pending)." --resume <session-id>
```

## Fase 3 — saída

Phase 3 is done. `python app.py` starts cleanly on port 5000, and all 22 endpoints still respond as before, apart from the intentional changes listed below. As you asked, AP06 (no authentication) is left pending, along with the fake login token.

```
================================
PHASE 3: REFACTORING COMPLETE
================================
## New Project Structure
task-manager-api/
├── app.py                     entry point shim (python app.py; still exports app, db)
├── seed.py                    dev seed via create_app(), atomic, hashed passwords
├── requirements.txt           marshmallow/requests removed; python-dotenv now used
├── .env.example               documents every config key
└── src/
    ├── app.py                 composition root: create_app()
    ├── config/settings.py     env-driven settings (SECRET_KEY, DATABASE_URL, APP_HOST/PORT, FLASK_DEBUG, CORS_ORIGINS)
    ├── database.py            SQLAlchemy instance + commit/rollback helper
    ├── models/                Task, User, Category: schema, domain rules, queries, public to_dict
    ├── services/report_service.py   stats/summary/user report (SQL aggregates)
    ├── controllers/           task, user, category, report, health: request flow only
    ├── views/                 blueprints: route table only (22 routes)
    ├── middlewares/error_handler.py  typed errors → {"error": msg}
    └── utils/                 constants, validators, errors, security (hashing), time (utcnow)

## Findings Addressed
  ✓ [CRITICAL] Hardcoded credentials (AP01) — SECRET_KEY/DB URI read from env (random key if unset); dead NotificationService with SMTP password deleted
  ✓ [CRITICAL] Insecure password storage (AP04) — werkzeug scrypt; old MD5 hashes accepted once and re-hashed on login
  ✓ [CRITICAL] Sensitive data exposure (AP05) — User.to_dict() no longer includes password
  ⚠ [CRITICAL] Unprotected destructive endpoints (AP06) — pending: needs an authentication feature (P06 scope rule, as you instructed)
  ✓ [HIGH] Fat controllers (AP07) — rules in models/report_service; controllers ≤ ~10 lines; categories got their own controller/routes; user→tasks cascade moved to the relationship
  ✓ [HIGH] Tight coupling (AP09) — create_app() composition root; no DB work at import; data access only in models/services
  ⚠ [HIGH] Insecure runtime config (AP11) — partial: debug off and 127.0.0.1 by default; CORS configurable (default "*" kept for compatibility); fake login token kept (contract, depends on AP06)
  ✓ [MEDIUM] N+1 queries (AP12) — joinedload + GROUP BY: /tasks, /users, /categories = 1 query each (constant with 210 tasks); summary 9 queries regardless of data size
  ✓ [MEDIUM] Input validation (AP13) — single validators module shared by create/update; type errors → 400
  ✓ [MEDIUM] Duplicated code (AP14) — one is_overdue(), one serializer per shape, one completion_rate()
  ✓ [MEDIUM] Broad exception handling (AP15) — no bare/broad except; central handler returns JSON 500 without internals
  ✓ [MEDIUM] Deprecated APIs (AP16) — utcnow() helper on datetime.now(timezone.utc); db.session.get / db.select everywhere
  ✓ [LOW] Magic numbers (AP18) — src/utils/constants.py
  ✓ [LOW] Poor naming (AP19) — t/u/c/p1..p5 replaced; payload names unchanged
  ✓ [LOW] Dead code / unused deps (AP20) — helpers.py, notification_service.py, unused methods/imports, 2 unused deps removed
  ✓ [LOW] print as logging (AP21) — logging module (print only kept for seed.py CLI output)
  ✓ [LOW] Verbose conditionals (AP22) — boolean expressions

## Behavior Changes (intentional)
  - GET /users/<id>, POST /users, PUT /users/<id>, POST /login: "password" key removed from user objects (AP05)
  - POST /tasks priority "alta", PUT /tasks title null, PUT /categories body null, GET /tasks/search?priority=abc: 500 HTML → 400 {"error": ...}
  - New 400s: invalid category color, non-boolean "active", empty user name on update, tags not list/string, non-string title
  - When one payload has several errors at once, the first error reported may differ
  - Framework errors (404 unknown route, 405, 415) are now JSON {"error": ...} instead of HTML (same status codes)
  - Server binds 127.0.0.1 with debug off by default (APP_HOST=0.0.0.0 / FLASK_DEBUG=true to restore); SECRET_KEY is random per boot unless set

## Validation
  ✓ Application boots without errors (python app.py → port 5000; no traceback or deprecation warning in log; seed.py runs with DeprecationWarning treated as an error)
  ✓ All endpoints respond correctly (22/22 routes exercised; 84/88 requests identical to baseline, other 4 are the intentional 500→400 fixes; 20/20 in-process checks pass)
  ✗ Zero anti-patterns remaining from the audit — not zero by design: AP06 and part of AP11 are pending (above); all other detection greps are clean
================================
```

Things you should know:
- **Port setting:** your shell exports `PORT=8080`, so on my first try the refactored app came up on 8080. I renamed the settings to `APP_HOST`/`APP_PORT` so `python app.py` stays on 5000.
- **Library docs:** I couldn't check the docs through Context7 (permission not granted). The new Flask-SQLAlchemy, SQLAlchemy and Werkzeug calls are confirmed only by these test runs against the installed versions.
- **Git:** nothing is committed or staged. The three modified `.claude/skills/refactor-arch` files were already changed before Phase 3; I didn't edit them.
- **Cleanup:** the test database and the baseline copy are deleted. Run `python seed.py` before the first boot.
- **Earlier count:** I said 94 baseline requests at one point; the real count is 88.

The smoke-test and comparison scripts are in the scratchpad if you want to re-run them:
- `/tmp/claude-1000/-home-cotriml-mba-ia-refactor-projects-skill-task-manager-api/79fb91be-cd3d-41eb-a1f6-61540860d360/scratchpad/smoke.py`
- `/tmp/claude-1000/-home-cotriml-mba-ia-refactor-projects-skill-task-manager-api/79fb91be-cd3d-41eb-a1f6-61540860d360/scratchpad/compare.py`
