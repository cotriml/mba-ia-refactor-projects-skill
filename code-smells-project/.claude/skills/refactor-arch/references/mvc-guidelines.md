# MVC Architecture Guidelines (Phase 3 target)

The target is a layered **MVC** architecture adapted to HTTP APIs, where the **View** is the HTTP
presentation layer (route table + JSON serialization), the **Controller** drives the request flow, and the
**Model** owns data and business rules.

```
HTTP request
   │
   ▼
[ Views / Routes ]  URL + method → controller function        (no logic)
   │
   ▼
[ Middlewares ]     auth guard, error handler, logging          (cross-cutting)
   │
   ▼
[ Controllers ]     parse input → validate → call model/service → build response
   │
   ▼
[ Services ]*       use cases spanning several models, external integrations (payment, e-mail)
   │
   ▼
[ Models ]          entities, persistence (parameterized SQL / ORM), domain rules
   │
   ▼
[ Database ]        connection management, schema, seed            (infrastructure)

* Services are part of the Model layer ("M"); create them only when a rule spans several entities or
  talks to an external system.
```

## 1. Layer responsibilities

### Models (`models/`)
- **Own**: entity definitions/schema, all queries (parameterized), domain rules intrinsic to the entity
  (`is_overdue()`, `calcular_total()`, stock checks, status transitions, password hashing helpers),
  serialization of the entity to a *public* dict (`to_dict()` without secrets).
- **Never**: import `request`/`req`/`res`, return HTTP status codes, call `jsonify`, read env vars directly.
- One module per entity/aggregate (`produto_model.py`, `courseModel.js`). Shared DB access goes through the
  connection provided by the infrastructure module — not through a global mutated with `global`.

### Services (`services/`, optional)
- Use cases spanning several models (checkout = user + enrollment + payment; order = order + items + stock),
  transaction boundaries, external integrations (payment gateway, e-mail/SMS notifications).
- Receive collaborators by parameter/constructor (dependency injection); no hidden globals.

### Controllers (`controllers/`)
- **Own**: the application flow for one domain: read path/query/body → validate (via validators) → call
  models/services → map the result to the response (status code + body).
- **Thin**: no SQL, no business formulas, no loops computing aggregates. Rule of thumb: ≤ ~25 lines per action.
- Signal errors by raising/throwing typed errors (`NotFoundError`, `ValidationError`) — the error middleware
  turns them into HTTP responses. No `try/except Exception` in every action.

### Views / Routes (`views/`)
- **Own**: the route table (URL + method → controller action), blueprint/router creation, optional
  response presenters/serializers.
- **Never**: business logic, DB access, validation.
- In a partially layered project that already has a `routes/` folder, that folder **is** the View layer: keep
  the name if renaming would add churn, but strip it down to route declarations.

### Middlewares (`middlewares/`)
- Centralized error handler (maps typed errors → JSON `{error/erro: message}` with the right status; logs
  unexpected errors; never returns stack traces or `str(e)` of unexpected exceptions).
- Auth/role guards (e.g. admin token for administrative endpoints).

### Config (`config/`)
- Single module reading **environment variables** with safe development defaults.
- Secrets have **no literal default**: generate an ephemeral random value for dev (`secrets.token_hex(32)`,
  `crypto.randomBytes(32)`) or leave empty and disable the feature. Provide `.env.example` documenting keys.
- `DEBUG` defaults to `false`; host/port/DB path/CORS origins configurable.

### Composition root / entry point
- An **app factory** (`create_app(config)` / `createApp({ config, db })`) wires config → DB → models/services →
  controllers → routes → middlewares. This is the only place where concrete dependencies are chosen.
- A thin **entry point** starts the server and keeps the original run command working.

## 2. Dependency rule

`views → controllers → services → models → database`. Dependencies only point downwards.
Models never import controllers/views; controllers never import the framework app object; config is read
only by the composition root (and passed down).

## 3. Target layouts per stack

### Python / Flask

```
<project>/
├── app.py                     # entry point shim: from src.app import create_app; app = create_app()
├── src/
│   ├── __init__.py
│   ├── app.py                 # composition root: create_app()
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py        # env-driven settings
│   ├── database.py            # connection management / ORM instance / schema + seed
│   ├── models/
│   │   ├── __init__.py
│   │   └── <entity>_model.py
│   ├── services/              # optional
│   │   └── <use_case>_service.py
│   ├── controllers/
│   │   ├── __init__.py
│   │   └── <entity>_controller.py
│   ├── views/
│   │   ├── __init__.py
│   │   └── <entity>_routes.py # Blueprints: route table only
│   ├── middlewares/
│   │   ├── __init__.py
│   │   └── error_handler.py
│   └── utils/                 # validators, security helpers, constants
├── requirements.txt
└── .env.example
```

Notes:
- Use absolute imports rooted at `src` (`from src.models.produto_model import ...`) so both `python app.py`
  and auxiliary scripts work from the project root.
- If auxiliary scripts import from the entry point (e.g. `from app import app, db`), keep those names exported
  by the root `app.py` shim.
- Raw `sqlite3`: open one connection per request via `flask.g` + `teardown_appcontext`, or a connection
  factory injected into the models — no module-level mutable connection.
- Flask-SQLAlchemy: keep a single `db = SQLAlchemy()` extension instance in `src/database.py` (this is the
  framework's intended app-scoped pattern, not AP08), initialized in `create_app`.

### Node.js / Express

```
<project>/
├── package.json               # "start": "node src/server.js"
├── .env.example
└── src/
    ├── server.js              # entry point: createApp() + listen(config.port)
    ├── app.js                 # composition root: createApp({ config, db })
    ├── config/
    │   └── index.js           # env-driven settings
    ├── database/
    │   ├── connection.js      # promisified driver wrapper (run/get/all/transaction)
    │   └── schema.js          # DDL + seed
    ├── models/
    │   └── <entity>Model.js   # factory: createXModel(db) → { findById, create, ... }
    ├── services/              # optional: checkoutService.js, paymentGateway.js, passwordHasher.js
    ├── controllers/
    │   └── <domain>Controller.js
    ├── views/
    │   └── <domain>Routes.js  # express.Router(): route table only
    ├── middlewares/
    │   ├── errorHandler.js
    │   └── asyncHandler.js    # wraps async controllers so rejections reach errorHandler
    └── utils/
        └── errors.js          # AppError, NotFoundError, ValidationError
```

Notes:
- Use factories with injected dependencies (`createCourseModel(db)`, `createCheckoutController({ checkoutService })`)
  instead of classes that build their own infrastructure.
- `async/await` everywhere; wrap the callback driver once in `database/connection.js`.

### Other stacks
Map the same layers to the idioms of the framework (e.g. FastAPI routers = views, Django views = controllers,
Django models = models; Spring `@RestController` = view+controller boundary, `@Service`, `@Repository`).
Keep the folder names `models/ controllers/ views|routes/ config/ middlewares/` whenever the framework allows.

## 4. Contract preservation checklist

- [ ] Every route of the Phase 1 inventory exists with the same method and path (incl. prefixes)
- [ ] Request field names unchanged (even if cryptic: rename internal variables only)
- [ ] Success status codes and response top-level keys unchanged
- [ ] Error responses keep the same key (`erro` vs `error`) used by the original project
- [ ] Run command unchanged (or `package.json` script updated so `npm start` still works)
- [ ] Seed/auxiliary scripts still run
- [ ] Intentional changes (security) listed under "Behavior Changes" in the Phase 3 summary
- [ ] No authentication added to endpoints that were public, except those that execute arbitrary SQL/code or
      wipe the database (see playbook P06 scope rule)

## 5. Definition of done (MVC)

- [ ] Directory structure follows the layout above for the detected stack
- [ ] No hardcoded secret in code; config module reads env vars
- [ ] Models abstract all data access; no SQL/ORM queries in controllers or views
- [ ] Views/routes contain only route declarations
- [ ] Controllers orchestrate flow; business rules live in models/services
- [ ] Centralized error handling middleware registered
- [ ] Single clear entry point + composition root
- [ ] Application boots; all original endpoints respond
