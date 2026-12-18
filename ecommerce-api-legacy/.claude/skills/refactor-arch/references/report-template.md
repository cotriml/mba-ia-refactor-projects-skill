# Audit Report Template (Phase 2)

The report is printed to the user **and** saved as Markdown (path from `$ARGUMENTS`, default
`reports/audit-report.md`). Follow this structure exactly — section order, headings and field labels are
fixed so reports from different projects can be compared.

## Rules

1. Header block between `================================` lines, as below.
2. `## Summary` line counts findings per severity; the counts must match the findings listed.
3. `## Findings` lists findings **sorted CRITICAL → HIGH → MEDIUM → LOW**; inside the same severity, order
   by catalog ID.
4. Each finding uses the exact field labels: `File:`, `Description:`, `Impact:`, `Recommendation:`.
   - Heading: `### [SEVERITY] <Catalog title> (<APxx>)`
   - `File:` one location per line when there are several (`- path:line`), each verified.
   - `Description:` what is wrong *here*, quoting the offending code in backticks.
   - `Impact:` concrete consequence for this project.
   - `Recommendation:` fix + playbook pattern ID (e.g. "P02 — parameterized queries").
5. `## Deprecated APIs` section is mandatory: list findings of AP16 by reference, or write
   "AP16 checked — no deprecated API usage found".
6. Footer with the total, then the confirmation question (the question is printed, not saved, when
   persisting the file is done before asking).
7. Prose language: Portuguese (pt-BR) for Description/Impact/Recommendation unless the user writes in another
   language; headings and labels stay in English as below.

## Template

````markdown
================================
ARCHITECTURE AUDIT REPORT
================================
Project: <project folder name>
Stack:   <Language> + <Framework> <version>
Files:   <N> analyzed | ~<LOC> lines of code
Date:    <YYYY-MM-DD>

## Summary
CRITICAL: <n> | HIGH: <n> | MEDIUM: <n> | LOW: <n>

## Findings

### [CRITICAL] <Title> (<APxx>)
File: <path>:<line or start-end>
Description: <what and where, quoting code>
Impact: <consequence>
Recommendation: <fix> (<Pxx>)

### [CRITICAL] <Title> (<APxx>)
File:
- <path>:<line>
- <path>:<line>
Description: ...
Impact: ...
Recommendation: ...

### [HIGH] ...

### [MEDIUM] ...

### [LOW] ...

## Deprecated APIs
- <API> at <path>:<line> → <modern replacement>   (or "AP16 checked — no deprecated API usage found")

## Architecture Notes
<2–5 bullet points: current architecture style, main coupling points, what the MVC target will look like>

================================
Total: <N> findings
================================
````

After printing the report, ask exactly:

```
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
```

## Example finding (filled)

```markdown
### [CRITICAL] SQL / query injection (AP02)
File:
- models.py:28
- models.py:47-50
- models.py:109-111
Description: Consultas montadas por concatenação de strings com dados da requisição, ex.: `"SELECT * FROM usuarios WHERE email = '" + email + "' AND senha = '" + senha + "'"`.
Impact: Um payload `' OR '1'='1` no login autentica sem senha; qualquer endpoint permite ler/alterar o banco inteiro.
Recommendation: Usar queries parametrizadas (`cursor.execute("... WHERE email = ?", (email,))`) em todo o repositório (P02).
```
