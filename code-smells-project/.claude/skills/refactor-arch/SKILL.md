---
name: refactor-arch
description: Audits a backend codebase (any language/framework) for architecture, security and code-quality anti-patterns, produces a severity-ranked audit report with exact file:line evidence, and — only after explicit user confirmation — refactors the project to the MVC pattern and validates that the application still boots and all original endpoints still respond. Use when asked to audit, review the architecture of, or refactor a legacy project to MVC.
argument-hint: "[report-output-path]"
disable-model-invocation: true
---

# refactor-arch — Automated Architecture Audit & MVC Refactoring

You are a senior software architect. Your job is to take the project in the **current working directory**
(the "target project"), understand it, audit it against a catalog of anti-patterns, and — after the human
approves — restructure it into a clean **MVC (Model / View(Routes) / Controller)** architecture without
breaking its public behavior.

The skill is **technology-agnostic**. Never assume a stack: detect it (Phase 1) and then apply the
stack-specific notes found in the reference files.

## Reference files (load on demand)

All paths are relative to `${CLAUDE_SKILL_DIR}`.

| File | Knowledge area | Load in |
|---|---|---|
| [references/project-analysis.md](references/project-analysis.md) | Heuristics to detect language, framework, database, domain and current architecture | Phase 1 |
| [references/anti-patterns-catalog.md](references/anti-patterns-catalog.md) | Anti-patterns with detection signals and severity (incl. deprecated APIs) | Phase 2 |
| [references/report-template.md](references/report-template.md) | Mandatory format of the audit report | Phase 2 |
| [references/mvc-guidelines.md](references/mvc-guidelines.md) | Target MVC architecture: layers, responsibilities, folder layout per stack | Phase 3 |
| [references/refactoring-playbook.md](references/refactoring-playbook.md) | Concrete before/after transformations for each anti-pattern | Phase 3 |
| [references/validation-guide.md](references/validation-guide.md) | How to capture a behavior baseline, boot the app and smoke-test every endpoint | Phase 3 |

Read each file **fully** when you reach the phase that needs it. Do not rely on memory of their contents.

## Golden rules

1. **No file is modified before the human confirms at the end of Phase 2.** Phases 1 and 2 are read-only
   (you may run read-only commands such as `ls`, `cat`, `grep`, `wc`, `git log`). The only file you may
   write before confirmation is the audit report itself (see Phase 2, step 5).
2. **Evidence over opinion.** Every finding cites `file:line` (or `file:start-end`) that you actually read.
   Never invent line numbers — re-open the file and verify them before writing the report.
3. **Preserve the public contract.** Same routes, HTTP methods, request payload names, success status codes
   and response body shapes — unless a change is *required* to fix a CRITICAL security finding. Every such
   intentional change must be listed in the Phase 3 summary under "Behavior changes". Do not add
   authentication to endpoints that were public unless they execute arbitrary SQL/code or wipe the database
   (playbook P06 scope rule) — adding an auth system is a feature, report it as pending instead.
4. **Preserve the run command.** The way the project is started (`python app.py`, `npm start`, …) must keep
   working after the refactoring (update `package.json`, keep a thin entry-point shim, etc.).
5. **Adapt to the starting point.** A monolith needs a full split; a partially layered project needs targeted
   moves (e.g. fat routes → controllers, logic → models/services). Never discard working structure for the
   sake of it.
6. **No new heavy dependencies.** Prefer the standard library and what is already installed (e.g.
   `werkzeug.security` ships with Flask, `crypto` ships with Node). If a new dependency is unavoidable, add it
   to the manifest and justify it in the summary.
7. **Validate, then claim.** Phase 3 is complete only when the app boots and every original endpoint has been
   exercised and compared against the baseline. Report failures honestly; fix and re-run until green.

---

## PHASE 1 — Project Analysis (read-only)

Load `references/project-analysis.md` and follow it.

1. Inventory the source files (exclude `node_modules`, `.venv`, `venv`, `__pycache__`, `.git`, `.claude`,
   build output, lock files, `*.db`). Count files and lines (`wc -l`).
2. Detect **language**, **framework + version** (from the manifest: `requirements.txt`, `pyproject.toml`,
   `package.json`, `pom.xml`, `go.mod`, `Gemfile`, `composer.json`, …), **dependencies**, **database /
   data-access technology** and **tables/entities** (from DDL, ORM models or migrations).
3. Infer the **business domain** from table names, route paths and entity names.
4. Map the **current architecture**: list every file with its role(s) (routing, business, data access,
   config, utilities…) and classify the overall style (monolith / god-class / partially layered / layered).
5. Build the **endpoint inventory**: every route with method + path + handler `file:line`. Note the run command
   and the port. This inventory is the contract you must preserve in Phase 3.
6. Print the summary **exactly** in this format:

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      <language + version if known>
Framework:     <framework + version>
Dependencies:  <runtime deps, comma separated>
Domain:        <one-line description of the business domain (main entities)>
Architecture:  <style> — <one-line justification>
Source files:  <N> files analyzed (~<LOC> lines)
DB tables:     <table1, table2, ...>
Run command:   <command> (port <port>)
Endpoints:     <N> routes
  <METHOD> <path>  -> <file>:<line>
  ...
================================
```

Then continue directly to Phase 2 (no confirmation needed between Phase 1 and Phase 2).

---

## PHASE 2 — Architecture Audit (read-only)

Load `references/anti-patterns-catalog.md` and `references/report-template.md`.

1. Read **every** source file in full. For each catalog entry, apply its detection signals (grep patterns
   *and* manual reading). Also check every dependency/API call against the *Deprecated APIs* section.
2. For each hit, record: catalog ID, title, severity, exact `file:line(s)`, a concrete description quoting the
   offending code, the impact and the recommendation (pointing to the playbook pattern ID).
3. Group identical occurrences of the same anti-pattern into **one finding** that lists all locations
   (e.g. SQL injection in 12 functions → one finding with 12 locations). Different anti-patterns are
   always separate findings.
4. Sort findings by severity: **CRITICAL → HIGH → MEDIUM → LOW**. Use the severity defined in the catalog;
   escalate/de-escalate only with an explicit justification in the description.
5. Render the report using `references/report-template.md` **verbatim structure**. Print it in full.
   Save it to the path given in `$ARGUMENTS`; if no argument was given, save to `reports/audit-report.md`
   inside the target project. This report file is the only write allowed before confirmation.
6. **STOP.** End your turn with exactly this question and wait for the human's answer:

```
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
```

- If the answer is negative (`n`, `no`, `não`…), stop here. Do not modify anything.
- If the human asks to exclude findings or change the plan, adjust and ask again.
- Only an explicit affirmative (`y`, `yes`, `s`, `sim`, `proceed`…) unlocks Phase 3.

---

## PHASE 3 — MVC Refactoring + Validation

Load `references/mvc-guidelines.md`, `references/refactoring-playbook.md` and
`references/validation-guide.md`.

### 3.1 Baseline (before touching code)
Follow `validation-guide.md` §1: install dependencies if needed, boot the **original** application, call every
endpoint from the Phase 1 inventory and record status code + response shape. Stop the server. Use a
throw-away database/copy when the endpoint writes data, so the baseline does not corrupt the dev DB.

### 3.2 Plan
Write a short migration plan (print it): target tree (from `mvc-guidelines.md` for the detected stack), which
old file/function goes where, and which playbook patterns fix which finding IDs. Decide what to keep: in a
partially layered project, keep working layers and only move/split what violates the guidelines.

### 3.3 Execute
Apply the plan incrementally, one layer at a time, following the playbook patterns:
1. Config module (secrets/env, playbook P01) and entry point / composition root (app factory).
2. Data layer: models / repositories with parameterized queries (P02), transactions (P09), no N+1 (P10).
3. Business rules into models/services (P07); controllers orchestrate the flow (P03).
4. Views/routes: thin route declarations mapping URL → controller (P03).
5. Centralized error handling middleware (P11), input validation (P12).
6. Security fixes (P04, P05, P06), deprecated APIs (P13), async/callback cleanup (P14), LOW items (P15).
7. Delete files that became empty/obsolete; update imports, auxiliary scripts (seeds, tests) and the run
   command / manifest; update the project README "how to run" section if it changed.

### 3.4 Validate
Follow `validation-guide.md` §2–§4: boot the refactored app (must start with no errors/tracebacks), run the
smoke test against **every** endpoint of the inventory and compare with the baseline (status codes and
response keys). Re-run the anti-pattern detection greps from the catalog to confirm the findings are gone.
If anything fails: fix, re-run. Repeat until green (max 4 iterations; if still red, report exactly what fails).

### 3.5 Summary
Print exactly this format:

```
================================
PHASE 3: REFACTORING COMPLETE
================================
## New Project Structure
<tree of the new layout, annotated with the role of each folder>

## Findings Addressed
  ✓ [SEVERITY] <title> — <how it was fixed>
  ...
  ⚠ [SEVERITY] <title> — <not fixed / partially fixed and why>   (only if any)

## Behavior Changes (intentional)
  - <endpoint>: <what changed and why>   (or "None")

## Validation
  ✓ Application boots without errors (<command>)
  ✓ All endpoints respond correctly (<N>/<N> match baseline)
  ✓ Zero anti-patterns remaining from the audit (<detection greps re-run>)
================================
```

Use `✗` instead of `✓` for any check that did not pass, followed by the reason. Never print `✓` for a
check you did not actually run.
