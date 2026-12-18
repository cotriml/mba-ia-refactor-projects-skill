# Validation Guide (Phase 3)

Validation proves two things: **the app boots without errors** and **every original endpoint still responds
like before**. It is done by comparing a *baseline* (original code) with the *refactored* code using the same
request sequence.

Work files (baseline, logs, responses) go to a scratch directory **outside** the project, e.g.
`${TMPDIR:-/tmp}/refactor-arch/<project-name>/`. Never commit them.

## 1. Baseline (before any change)

1. **Dependencies.** Install them if missing, without touching the manifest:
   - Python: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` (`.venv/` must be git-ignored).
   - Node: `npm install` (or `npm ci` when a lock file exists).
2. **Isolated copy.** Copy the project to the scratch dir and run the baseline there, so that writes made by
   the smoke test (and DB files created on boot) do not touch the real project:
   ```bash
   SCRATCH=${TMPDIR:-/tmp}/refactor-arch/$(basename "$PWD")
   rm -rf "$SCRATCH/baseline" && mkdir -p "$SCRATCH/baseline"
   rsync -a --exclude .git --exclude node_modules --exclude .venv --exclude '*.db' ./ "$SCRATCH/baseline/"
   # reuse installed deps
   [ -d node_modules ] && ln -s "$PWD/node_modules" "$SCRATCH/baseline/node_modules"
   ```
   (If `rsync` is unavailable use `cp -r` and delete the excluded folders afterwards.)
3. **Pre-boot steps** documented in the README (seed scripts, migrations) must also be run in the copy.
4. **Boot** in background, wait for the port, run the smoke test (§3), save the output to
   `$SCRATCH/baseline.txt`, then stop the server (§2).

## 2. Booting and stopping the application

```bash
PORT=5000                                   # from Phase 1
lsof -i :$PORT -t >/dev/null 2>&1 && echo "port $PORT busy — stop the other process first"
(cd <dir> && <run command> > "$SCRATCH/server.log" 2>&1 &) ; sleep 0.5
for i in $(seq 1 30); do curl -s -o /dev/null "http://127.0.0.1:$PORT/" && break; sleep 0.5; done
cat "$SCRATCH/server.log"                   # must contain no Traceback / Error
```
- Python: `<run command>` = `.venv/bin/python app.py` (absolute path to the venv's python when running in the copy).
- Node: `npm start`.
- Stop with `kill <pid>` of the process you started (find it with `lsof -i :$PORT -t`). Never kill processes
  you did not start.
- **Boot criteria:** process alive, port answering, no traceback/stack trace/`Error` in the log.

## 3. Smoke test script

Build the request list from the Phase 1 endpoint inventory. Order requests so the sequence is replayable:
1. read-only `GET`s (lists, health, reports, index);
2. creates (`POST`) with valid payloads → capture the created ids if needed;
3. reads/updates of the created resources (`GET /x/<id>`, `PUT`);
4. invalid-input cases (missing field, wrong type, unknown id → expect 400/404);
5. deletes and destructive/admin endpoints **last**.

Every endpoint in the inventory must appear at least once. Template:

```bash
BASE=http://127.0.0.1:$PORT
OUT=$SCRATCH/$1.txt                          # baseline | after
: > "$OUT"
req() {  # req METHOD PATH [JSON_BODY] [EXTRA_CURL_ARGS...]
  local method=$1 path=$2 body=${3:-}; shift 3 2>/dev/null || shift $#
  local resp code
  if [ -n "$body" ]; then
    resp=$(curl -s -w '\n%{http_code}' -X "$method" "$BASE$path" -H 'Content-Type: application/json' -d "$body" "$@")
  else
    resp=$(curl -s -w '\n%{http_code}' -X "$method" "$BASE$path" "$@")
  fi
  code=$(printf '%s' "$resp" | tail -n1)
  printf '%s %s -> %s | %s\n' "$method" "$path" "$code" "$(printf '%s' "$resp" | sed '$d' | head -c 300 | tr '\n' ' ')" >> "$OUT"
}
req GET /health
req POST /produtos '{"nome":"Produto Teste","preco":10.5,"estoque":3,"categoria":"geral"}'
req GET /produtos/1
# ... one line per endpoint/case ...
cat "$OUT"
```

## 4. Comparison rules (refactored vs baseline)

Run the same script against the refactored app (in the real project directory, with a fresh DB — remove
or move the dev DB file to the scratch dir first and restore/recreate it afterwards) and compare
`baseline.txt` with `after.txt`:

| Check | Pass condition |
|---|---|
| Status codes | identical for every request, except intentional behavior changes |
| Response shape | same top-level keys (`dados`, `sucesso`, `mensagem`, `erro`, …) and same item keys in lists |
| Values | equal for deterministic data (seeded rows, computed totals); timestamps/ids may differ |
| Intentional changes | only those listed under "Behavior Changes" (e.g. password removed from user payload, admin endpoint now 403 without token, 500 → 400 for invalid input) |

Also verify:
- the **error path** of each layer (unknown id → 404 from the controller, invalid payload → 400 from the
  validators, unexpected exception → 500 JSON from the error middleware without internals);
- auxiliary scripts still run (e.g. `python seed.py`);
- anti-pattern greps from the catalog for every reported finding now return no matches (e.g. no
  `"... " + str(` in SQL, no literal secrets, no `hashlib.md5`, no `datetime.utcnow`).

## 5. Reporting

In the Phase 3 summary, report:
- the boot command and that the log was clean;
- `<passed>/<total>` endpoint checks matching the baseline, listing any differences and why;
- the greps re-run.

If a check fails, fix the code and re-run the whole smoke test (not only the failing request). After
validation, stop every server you started and delete the scratch DB files you created.
