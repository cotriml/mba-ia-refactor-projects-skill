# Execução da skill — Projeto 2 (ecommerce-api-legacy)

Execução real em modo headless do Claude Code 2.1.332 (`claude -p`). Saída copiada sem edição de conteúdo.

```
$ cd ecommerce-api-legacy && claude -p "/refactor-arch ../reports/audit-project-2.md"
```

## Fase 1 — saída

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      JavaScript (Node.js v20.19.5, no engines pin)
Framework:     Express 4.x (^4.18.2)
Dependencies:  express, sqlite3 (^5.1.6)
Domain:        LMS / online-course platform with checkout (users, courses, enrollments, payments, audit_logs)
Architecture:  Monolith / God Class — AppManager.js creates the DB, the schema and seeds, registers every route, runs SQL and holds the payment/report rules
Source files:  3 files analyzed (~180 lines)
DB tables:     users, courses, enrollments, payments, audit_logs (SQLite in-memory, no FKs)
Run command:   npm start → node src/app.js (port 3000)
Endpoints:     3 routes
  POST   /api/checkout                 -> src/AppManager.js:28
  GET    /api/admin/financial-report   -> src/AppManager.js:80
  DELETE /api/users/:id                -> src/AppManager.js:131
================================
```

## Fase 2 — saída final do turno (relatório completo em [../audit-project-2.md](../audit-project-2.md))



Report saved to `/home/cotriml/mba-ia-refactor-projects-skill/reports/audit-project-2.md`.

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
ecommerce-api-legacy/
├── package.json             # "start": "node src/server.js"
├── .env.example             # PORT, DB_PATH, LOG_LEVEL, PAYMENT_GATEWAY_KEY, SEED_USER_PASSWORD
└── src/
    ├── server.js            # entry point: config → DB init → createApp → listen
    ├── app.js               # composition root createApp({config, db, logger}); `node src/app.js` still works
    ├── config/index.js      # env-driven settings, no literal secrets
    ├── database/
    │   ├── connection.js    # promisified sqlite3 + serialized transaction()
    │   └── schema.js        # DDL with FKs ON DELETE CASCADE + seed (hashed password)
    ├── models/              # Model: parameterized SQL per entity
    │   ├── index.js  userModel.js  courseModel.js  enrollmentModel.js  paymentModel.js  auditLogModel.js
    ├── services/            # Model (use cases): checkoutService, financialReportService,
    │                        #   paymentGateway (card rule + masking), passwordHasher (scrypt)
    ├── controllers/         # Controller: checkout, report, user (validate → service → response)
    ├── views/               # View: Express routers, route table only
    ├── middlewares/         # asyncHandler, central errorHandler
    └── utils/               # errors (typed), validators, cache (bounded), logger (leveled)
(removed: src/AppManager.js, src/utils.js) — 27 files, ~577 lines

## Findings Addressed
  ✓ [CRITICAL] Hardcoded credentials (AP01) — config/index.js reads env vars; unused dbUser/dbPass/smtpUser dropped; .env.example added
  ✓ [CRITICAL] God Class (AP03) — AppManager split into config/database/models/services/controllers/views
  ✓ [CRITICAL] Insecure password storage (AP04) — salted crypto.scrypt; no "123456" default (random password instead); seed password hashed and read from env/random
  ✓ [CRITICAL] Sensitive data exposure (AP05) — card masked (**** 4444), gateway key never logged
  ⚠ [CRITICAL] Unprotected admin endpoints (AP06) — pending: needs an authentication feature. The playbook scope rule (P06) only guards endpoints that run client SQL or wipe the DB. The report and the user DELETE keep their public contract.
  ✓ [HIGH] Fat controller (AP07) — payment rule → paymentGateway, checkout flow → checkoutService, aggregation → financialReportService
  ✓ [HIGH] Global mutable state (AP08) — globalCache/totalRevenue removed; bounded cache injected by the composition root
  ✓ [HIGH] Tight coupling (AP09) — factories with injected db/models/services; single composition root
  ✓ [HIGH] Missing transactions / integrity (AP10) — user+enrollment+payment+audit in one transaction; FKs ON DELETE CASCADE + PRAGMA foreign_keys
  ✓ [MEDIUM] N+1 queries (AP12) — report uses a single LEFT JOIN query (was 1 + C + 2E)
  ✓ [MEDIUM] Missing validation (AP13) — validateCheckoutPayload / parsePositiveInt → 400 instead of a process crash
  ✓ [MEDIUM] Silent error handling (AP15) — promise rejections → central errorHandler; no stack traces to clients
  ✓ [MEDIUM] Callback hell (AP17) — async/await everywhere; no `self = this`, no manual counters
  ✓ [LOW] Magic numbers/strings (AP18) — PAYMENT_STATUS, APPROVED_CARD_PREFIX, PORT via config
  ✓ [LOW] Poor naming (AP19) — internal names (name, email, courseId, cardNumber); payload fields unchanged
  ✓ [LOW] Dead code (AP20) — unused imports/exports/config removed
  ✓ [LOW] console.log as logging (AP21) — leveled logger module

## Behavior Changes (intentional)
  - POST /api/checkout with a non-string `card` (e.g. a number): process crash → 400 "Bad Request" (AP13)
  - POST /api/checkout with malformed JSON: 400 HTML with stack trace → 400 "Bad Request" (AP15)
  - POST /api/checkout denied payment: same 400 response, but a new user is no longer persisted before the denial (AP10)
  - DELETE /api/users/:id: enrollments/payments are now removed with the user, so the report no longer lists "Unknown" orphans and Docker revenue drops by the deleted user's payment (AP10). Body text changed from "Usuário deletado, mas as matrículas e pagamentos ficaram sujos no banco." to "Usuário deletado".
  - DELETE /api/users/<non-integer>: 200 → 400 "Bad Request" (AP13)
  - GET /api/admin/financial-report: order is now deterministic (course id, enrollment id); before it depended on callback timing. Same keys and values.

## Validation
  ✓ Application boots without errors (`PORT=3100 npm start` and `node src/app.js`; clean logs)
  ✓ All endpoints respond correctly (3/3 endpoints; 14 smoke requests: 11/14 identical status + body shape, 3/14 differ only as listed above). Extra checks: rollback leaves no partial writes, unexpected error → 500 with no internals, 20/20 parallel checkouts OK.
  ✓ Zero anti-patterns remaining from the audit (16 of 17 resolved, AP06 pending by design). Catalog greps for AP01–AP05, AP07–AP09, AP12, AP16, AP17, AP19, AP20 found nothing. AP21: console.log only inside utils/logger.js.
================================
```

Notes:
- **Port 3000 was occupied** by a process I didn't start, so I left it alone. All validation ran on port 3100 (in the original's case, inside a throwaway copy). The default is still 3000.
- **AP06 vs. the audit report:** the audit's Architecture Notes said I'd add an admin token. During Phase 3 the playbook's scope rule overrode that, so the two endpoints stay public. If you want them protected anyway, I can add an `ADMIN_TOKEN` guard; that's a contract change for both endpoints.
- **Not committed.** The `.claude/skills/...` files and `../README.md` / `../prompt.md` already had uncommitted changes I didn't make, and I didn't touch them.
- Baseline and after results are in `/tmp/claude-1000/-home-cotriml-mba-ia-refactor-projects-skill-ecommerce-api-legacy/35a06888-7894-4e47-9e5b-f3a385dce631/scratchpad/baseline.txt` and `/tmp/claude-1000/-home-cotriml-mba-ia-refactor-projects-skill-ecommerce-api-legacy/35a06888-7894-4e47-9e5b-f3a385dce631/scratchpad/after.txt`.
