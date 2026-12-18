# Refatoração Arquitetural Automatizada com a Skill `refactor-arch`

Este repositório contém a skill **`refactor-arch`** para o **Claude Code**. Ela analisa um backend legado, gera
um relatório de auditoria com severidade e `arquivo:linha` exatos e, **depois de confirmação humana**,
refatora o projeto para o padrão **MVC**. Por fim, valida que a aplicação sobe e que todos os endpoints
originais continuam respondendo.

A skill foi executada nos 3 projetos legados do desafio:

| Projeto | Stack | Situação inicial |
|---|---|---|
| `code-smells-project/` | Python 3 + Flask 3.1.1 + sqlite3 | E-commerce "pseudo-MVC" em 4 arquivos |
| `ecommerce-api-legacy/` | Node.js 20 + Express 4 + sqlite3 | LMS com checkout em uma God Class (`AppManager.js`) |
| `task-manager-api/` | Python 3 + Flask 3.0 + Flask-SQLAlchemy | Task manager parcialmente em camadas |

- Skill: [`code-smells-project/.claude/skills/refactor-arch/`](code-smells-project/.claude/skills/refactor-arch/SKILL.md), com cópias idênticas nos outros dois projetos.
- Relatórios da Fase 2: [`reports/audit-project-1.md`](reports/audit-project-1.md), [`reports/audit-project-2.md`](reports/audit-project-2.md), [`reports/audit-project-3.md`](reports/audit-project-3.md)
- Logs de execução e de validação: [`reports/logs/`](reports/logs/)

---

## A) Análise Manual

Antes de escrever a skill, li o código dos três projetos linha a linha. A tabela abaixo mostra os problemas
que considerei mais relevantes, com a severidade da escala do desafio. Eles serviram de base para o
catálogo de anti-patterns.

### Projeto 1 — `code-smells-project` (Python/Flask, E-commerce)

| # | Severidade | Problema | Onde | Por que é relevante |
|---|---|---|---|---|
| 1 | CRITICAL | **SQL Injection** em praticamente todas as queries (concatenação de strings) | `models.py:28, 47-50, 57-61, 92, 109-111, 126-129, 280, 289-297` | O login com `' OR '1'='1' --` entra como admin sem senha, e `/produtos/busca?q=` permite `UNION SELECT` em qualquer tabela. |
| 2 | CRITICAL | **Credenciais hardcoded** e expostas: `SECRET_KEY` fixa, devolvida também no `/health` junto com `debug` e `db_path` | `app.py:7`, `controllers.py:285-289` | Quem acessa o repositório, ou simplesmente chama `GET /health`, consegue a chave que assina as sessões. |
| 3 | CRITICAL | **Endpoints administrativos sem autenticação** que executam SQL arbitrário (`/admin/query`) e apagam o banco (`/admin/reset-db`) | `app.py:47-78` | Qualquer pessoa na rede pode executar `DROP TABLE` ou zerar a loja. |
| 4 | CRITICAL | **Senhas em texto puro**, gravadas e comparadas dentro do SQL, e devolvidas em `GET /usuarios` | `database.py:75-83`, `models.py:79-86, 95-102, 109-111, 126-129` | Um único GET vaza a senha de todos os clientes, o que também é uma violação de LGPD. |
| 5 | CRITICAL | **God File / camadas falsas**: `models.py` junta SQL, serialização e regra de desconto de 4 domínios. `controllers.py` junta validação, notificações e SQL direto. | `models.py:1-314`, `controllers.py:1-292` | Os nomes sugerem MVC, mas nenhuma responsabilidade está isolada e nada pode ser testado sozinho. |
| 6 | HIGH | **Estado global mutável**: uma conexão SQLite global (`global db_connection`) com `check_same_thread=False` | `database.py:4-11` | Todas as requisições concorrentes compartilham a mesma transação, e o commit de uma grava escritas parciais de outra. |
| 7 | HIGH | **Regras de negócio no controller/model errado**: validação, máquina de status, "notificações" com `print` e faixas de desconto misturadas com SQL | `controllers.py:28-54, 208-210, 242-250`, `models.py:256-262` | A regra muda em vários lugares e já diverge: o create valida categoria, o update não. |
| 8 | HIGH | **`debug=True` em `0.0.0.0`** e CORS aberto | `app.py:8-9, 88` | O debugger do Werkzeug exposto na rede permite execução remota de código. |
| 9 | MEDIUM | **N+1 queries** na listagem de pedidos: uma query por pedido e outra por item | `models.py:171-233` | Listar N pedidos com M itens custa 1 + N + N·M queries. |
| 10 | MEDIUM | **Validação ausente/duplicada**: o `login` e a atualização de status quebram com corpo vazio, e `preco` como string gera 500 | `controllers.py:169-171, 239-240, 26-54 vs 66-90` | Entrada inválida vira erro 500 e a validação está duplicada entre create e update. |
| 11 | MEDIUM | **`except Exception` retornando `str(e)`** em todos os handlers | `controllers.py:10-12 … 291-292` | Vaza detalhes internos, como erros de SQL que facilitam o item 1, e o formato de erro fica inconsistente. |
| 12 | LOW | **Magic numbers**: faixas `10000/0.1`, `5000/0.05`, `1000/0.02` e listas de status/categorias inline | `models.py:257-262`, `controllers.py:52, 242` | Regra de negócio sem nome, espalhada pelo código. |
| 13 | LOW | **`print` como log** e nomes ruins (`id` sombreando o builtin, `cursor2/cursor3`) | `controllers.py:8, 57, 106, 161, 179, 208-210`, `models.py:187-191` | Não há nível de log nem stack trace, e a leitura fica mais difícil. |
| 14 | LOW | **Imports não usados** (`os`, `sqlite3`) | `database.py:2`, `models.py:2` | Ruído no código. |

### Projeto 2 — `ecommerce-api-legacy` (Node.js/Express, LMS com checkout)

| # | Severidade | Problema | Onde | Por que é relevante |
|---|---|---|---|---|
| 1 | CRITICAL | **Credenciais hardcoded**: senha do banco, chave `pk_live_` do gateway de pagamento e usuário SMTP | `src/utils.js:1-7` | Segredos de produção ficam versionados, e trocá-los exige deploy. |
| 2 | CRITICAL | **God Class** `AppManager`: cria o banco, o schema e o seed, registra as rotas, processa pagamento, faz auditoria e gera o relatório financeiro | `src/AppManager.js:4-141` | Viola completamente o SRP. Não há como testar o checkout sem subir tudo. |
| 3 | CRITICAL | **"Criptografia" caseira** (`badCrypto`): base64 repetido e truncado em 10 caracteres, com senha padrão `"123456"` | `src/utils.js:17-23`, `src/AppManager.js:68` | O resultado é reversível e colide com facilidade. Na prática é texto puro. |
| 4 | CRITICAL | **Dados sensíveis em log**: o número do cartão e a chave do gateway vão para o `console.log` | `src/AppManager.js:45` | Viola PCI-DSS. Os logs passam a conter PAN e segredo. |
| 5 | HIGH | **Falta de transação/integridade**: o checkout grava matrícula, pagamento e auditoria sem transação, e `DELETE /api/users/:id` deixa matrículas e pagamentos órfãos (o próprio código admite isso na resposta) | `src/AppManager.js:50-63, 131-137` | Uma falha no meio do caminho deixa matrícula sem pagamento, e o banco acumula lixo. |
| 6 | HIGH | **Estado global mutável** (`globalCache`, `totalRevenue`) e **acoplamento sem DI** (`new sqlite3.Database` dentro da classe) | `src/utils.js:9-15`, `src/AppManager.js:7` | Há estado compartilhado escondido e não dá para trocar o banco em testes. |
| 7 | MEDIUM | **N+1 + callback hell** no relatório financeiro: uma query por curso, mais duas por matrícula, com contadores manuais | `src/AppManager.js:80-129` | Latência linear e erros ignorados. Se `err` vier preenchido, `enrollments.length` derruba o processo. |
| 8 | MEDIUM | **Erros silenciados e validação fraca**: callbacks ignoram `err`, e não há checagem de tipo de `c_id` nem de formato de e-mail | `src/AppManager.js:57, 92-93, 104-106, 133`, `35` | Falhas passam despercebidas e algumas requisições podem ficar sem resposta. |
| 9 | LOW | **Nomes crípticos** (`u, e, p, cid, cc`, `badCrypto`, "Frankenstein LMS") | `src/AppManager.js:29-33`, `src/app.js:13` | Prejudica a leitura do domínio. |
| 10 | LOW | **Magic numbers/strings**: `10000` iterações, `substring(0, 10)`, a regra `cc.startsWith("4")` e a porta `3000` | `src/utils.js:19-22`, `src/AppManager.js:46` | Regra de negócio sem nome. |
| 11 | LOW | **Código morto**: `totalRevenue` é importado e nunca usado, e `dbUser`/`dbPass`/`smtpUser` não são lidos | `src/AppManager.js:2`, `src/utils.js:2-5, 10` | Ruído e uma falsa sensação de que existe configuração. |

### Projeto 3 — `task-manager-api` (Python/Flask + SQLAlchemy, Task Manager)

| # | Severidade | Problema | Onde | Por que é relevante |
|---|---|---|---|---|
| 1 | CRITICAL | **Credenciais hardcoded**: `SECRET_KEY` e usuário/senha do SMTP | `app.py:13`, `services/notification_service.py:7-10` | Segredos ficam versionados no repositório. |
| 2 | CRITICAL | **Hash de senha MD5 sem salt**, com comparação não constante | `models/user.py:27-32` | MD5 sem salt é revertido instantaneamente com rainbow tables. |
| 3 | CRITICAL | **Hash de senha exposto na API**: `User.to_dict()` inclui `password` e é usado em `GET /users/<id>`, `POST /users`, `PUT /users/<id>` e `POST /login` | `models/user.py:16-25`, `routes/user_routes.py:33, 85, 129, 209` | Somado ao item 2, entrega a senha de qualquer usuário. |
| 4 | HIGH | **Rotas gordas**: estatísticas, regra de "atrasada", validação e acesso a dados dentro dos handlers. `services/` e `utils/` existem, mas não são usados. O CRUD de categorias está em `report_routes.py`. | `routes/report_routes.py:12-101`, `routes/task_routes.py:11-63, 85-154` | Há camadas de fachada. Regras como `Task.is_overdue()` existem e são reimplementadas em 6 lugares. |
| 5 | HIGH | **`debug=True` em `0.0.0.0`**, CORS aberto e token falso (`'fake-jwt-token-' + id`) | `app.py:15, 34`, `routes/user_routes.py:210` | O debugger permite RCE, e o token pode ser forjado para qualquer usuário. |
| 6 | MEDIUM | **N+1 queries**: `User.query.get`/`Category.query.get` a cada task, `len(u.tasks)` a cada usuário e um `count()` por status/prioridade | `routes/task_routes.py:41-57`, `routes/user_routes.py:22`, `routes/report_routes.py:15-28, 55-56, 163` | `GET /tasks` com 1.000 tasks dispara cerca de 2.000 queries. |
| 7 | MEDIUM | **APIs deprecated**: `datetime.utcnow()` (deprecated desde o Python 3.12) e `Model.query.get()` (API legada no SQLAlchemy 2.x) | `models/*.py`, `routes/*.py` (≈ 30 ocorrências) | Geram warnings hoje e vão quebrar em upgrades futuros. |
| 8 | MEDIUM | **`except:` nu** e validação sem tipo: `priority: "alta"` gera `TypeError` e resposta 500 | `routes/task_routes.py:62, 113, 137, 182, 204, 236`, `routes/report_routes.py:186, 196-197` | Esconde bugs e transforma erros do cliente em 500. |
| 9 | LOW | **Imports e dependências não usados** (`os, sys, json, time`, `marshmallow`, `requests`), além de constantes definidas e nunca usadas | `app.py:7`, `routes/task_routes.py:7`, `utils/helpers.py:110-116`, `requirements.txt` | Ruído e superfície de dependências maior. |
| 10 | LOW | **Condicionais verbosas** (`if x: return True else: return False`) e `print` como log | `models/task.py:38-60`, `models/user.py:34-38`, `routes/*.py` | Prejudicam a leitura. |

---

## B) Construção da Skill

### Estrutura

```
.claude/skills/refactor-arch/
├── SKILL.md                              # o "prompt": papel, regras de ouro e as 3 fases
└── references/
    ├── project-analysis.md               # Fase 1: heurísticas de linguagem, framework, banco, domínio, arquitetura e endpoints
    ├── anti-patterns-catalog.md          # Fase 2: 22 anti-patterns (AP01–AP22) com sinais de detecção e severidade
    ├── report-template.md                # Fase 2: formato fixo do relatório
    ├── mvc-guidelines.md                 # Fase 3: camadas, responsabilidades, regra de dependência e layout por stack
    ├── refactoring-playbook.md           # Fase 3: 15 padrões de transformação (P01–P15) com código antes/depois
    └── validation-guide.md               # Fase 3: baseline, boot, smoke test e comparação
```

| Área exigida | Arquivo |
|---|---|
| Análise de projeto | `project-analysis.md` |
| Catálogo de anti-patterns (≥ 8, incluindo APIs deprecated) | `anti-patterns-catalog.md`: 22 entradas, 6 CRITICAL, 5 HIGH, 6 MEDIUM e 5 LOW; a AP16 cobre APIs deprecated |
| Template de relatório | `report-template.md` |
| Guidelines de arquitetura | `mvc-guidelines.md` |
| Playbook de refatoração (≥ 8 padrões) | `refactoring-playbook.md`: 15 padrões com exemplos em Python e JavaScript |
| (extra) Validação | `validation-guide.md` |

### Decisões de design

- **O `SKILL.md` é curto e procedural.** Ele traz o papel, 7 regras de ouro e um passo a passo para cada fase,
  com o formato de saída exato de cada uma. Todo o conhecimento de domínio fica nos arquivos de referência,
  que a skill carrega *sob demanda* em cada fase (*progressive disclosure*). Assim o prompt inicial continua
  pequeno e o agente lê só o que precisa naquele momento.
- **A invocação é manual.** A frontmatter usa `disable-model-invocation: true`, porque a skill altera código.
  Ela só roda quando alguém digita `/refactor-arch`. O argumento opcional (`argument-hint: [report-output-path]`)
  define onde o relatório é salvo, por exemplo `/refactor-arch ../reports/audit-project-1.md`.
- **A Fase 2 é um portão de segurança.** As Fases 1 e 2 são somente leitura. O único arquivo escrito é o próprio
  relatório. A skill termina o turno com `Proceed with refactoring (Phase 3)? [y/n]` e só continua com uma resposta afirmativa.
- **Evidência acima de opinião.** Cada finding precisa citar `arquivo:linha` que o agente realmente leu, e a skill
  exige reabrir o arquivo para conferir as linhas. Ocorrências do mesmo anti-pattern são agrupadas em um
  único finding com várias localizações, o que deixa o relatório legível e comparável entre projetos.
- **O contrato público é preservado.** Rotas, métodos, nomes de campos do payload, status de sucesso e chaves das respostas
  continuam iguais. Qualquer mudança intencional (por segurança) aparece na seção "Behavior Changes" do resumo da Fase 3.
- **A validação é comparativa.** Antes de mexer no código, a Fase 3 sobe a aplicação **original** em uma cópia isolada
  e grava um *baseline* de todos os endpoints. Depois roda o mesmo smoke test na versão refatorada e compara.
  Assim, "os endpoints continuam respondendo" é verificado, não presumido.

### Anti-patterns do catálogo e por quê

| ID | Anti-pattern | Sev. | Motivação (vista na análise manual) |
|---|---|---|---|
| AP01 | Credenciais hardcoded | CRITICAL | Aparece nos 3 projetos (`SECRET_KEY`, `pk_live_`, SMTP) |
| AP02 | SQL injection | CRITICAL | Concatenação em todo o `models.py` do projeto 1 |
| AP03 | God Class / God File | CRITICAL | `AppManager.js` e `models.py` |
| AP04 | Armazenamento inseguro de senha | CRITICAL | Texto puro, `badCrypto` e MD5, um em cada projeto |
| AP05 | Exposição de dados sensíveis | CRITICAL | Senha em `to_dict`, cartão no log, segredo no `/health` |
| AP06 | Endpoints administrativos desprotegidos | CRITICAL | `/admin/query` executa SQL arbitrário |
| AP07 | Regra de negócio no controller | HIGH | Rotas gordas no projeto 3 e desconto/notificação no projeto 1 |
| AP08 | Estado global mutável | HIGH | `global db_connection` e `globalCache` |
| AP09 | Acoplamento / sem DI | HIGH | Falta de app factory; o `AppManager` cria o próprio banco |
| AP10 | Falta de transação / integridade | HIGH | Checkout e pedido sem transação, `DELETE` que deixa órfãos |
| AP11 | Configuração insegura | HIGH | `debug=True`, `0.0.0.0`, CORS `*`, token falso |
| AP12 | N+1 queries | MEDIUM | Pedidos, relatório financeiro, `GET /tasks` |
| AP13 | Validação ausente/duplicada | MEDIUM | 500 em entrada inválida |
| AP14 | Código duplicado | MEDIUM | Regra "overdue" copiada 6 vezes, `row→dict` repetido |
| AP15 | Exceções genéricas / vazamento de erro | MEDIUM | `except:` e `str(e)` na resposta |
| AP16 | **APIs deprecated** (tabela Python/Flask/SQLAlchemy/Node/Express com o equivalente moderno) | MEDIUM | `datetime.utcnow`, `Query.get` |
| AP17 | Callback hell | MEDIUM | Relatório financeiro do projeto 2 |
| AP18–AP22 | Magic numbers, nomes ruins, código morto, `print` como log, condicionais verbosas | LOW | Presentes nos 3 projetos |

Cada entrada traz **sinais de detecção acionáveis**: regex de `grep` para Python e JS, além do que observar na
leitura manual, como "`cursor.execute(` dentro de `for row in rows:`". Também aponta o padrão do playbook que corrige o problema.

### Como a skill ficou agnóstica de tecnologia

1. **Detectar antes de assumir.** A Fase 1 identifica a stack pelos manifestos (`requirements.txt`, `package.json`,
   `pom.xml`, `go.mod`…) e confirma pelos imports. As tabelas de heurística cobrem Python, JS/TS, Java, Go, Ruby, PHP e C#.
2. **Catálogo por conceito, sinais por linguagem.** O anti-pattern é descrito de forma conceitual ("query montada com dados
   do usuário"), e os sinais de detecção trazem variantes para cada ecossistema.
3. **Layout MVC por stack.** O `mvc-guidelines.md` define as mesmas camadas (models / controllers / views / middlewares /
   config / composition root) e mostra como materializá-las em Flask, em Express e, de forma genérica, em outros frameworks.
4. **Playbook bilíngue.** Os 15 padrões têm exemplos em Python e em JavaScript.
5. **Adaptação ao ponto de partida.** A regra de ouro nº 5 diz que um monolito recebe split completo e um projeto parcialmente
   em camadas recebe movimentos cirúrgicos, mantendo a estrutura que já funciona.

A prova é que a **mesma pasta**, copiada sem nenhuma alteração, funcionou nos três projetos.

### Desafios encontrados e como resolvi

| Desafio | Solução |
|---|---|
| **Segurança vs. contrato**: na primeira execução no projeto 3, o agente parou para perguntar se devia exigir autenticação nos `DELETE` e na troca de `role`. Isso quebraria clientes que hoje funcionam. | Criei a **regra de escopo do P06**: só endpoints que executam SQL/código arbitrário ou apagam o banco inteiro ganham guarda (fail-closed). Para os demais, criar autenticação seria uma *feature*, não refatoração, então a AP06 é reportada como pendente. A regra entrou no `SKILL.md`, no playbook e no checklist de contrato. |
| **Validar "endpoints continuam respondendo" sem sujar o banco de dev** | O `validation-guide.md` manda gerar o baseline em uma **cópia isolada** do projeto (`/tmp/refactor-arch/<projeto>/`), com a ordem das requisições definida (GETs → creates → updates → erros → deletes e destrutivos por último). |
| **Senhas legadas (texto puro/MD5) num banco já existente**: trocar o hash quebraria o login de usuários antigos | O padrão P04 faz **upgrade transparente**: aceita o formato legado uma única vez e regrava a senha com `scrypt`/`pbkdf2` no login bem-sucedido. |
| **Projeto com SQLAlchemy vs. projeto com SQL cru**: a "conexão global" do Flask-SQLAlchemy (`db = SQLAlchemy()`) é o padrão do framework, não a AP08 | As guidelines deixam isso explícito, para evitar falso positivo e refatoração desnecessária. |
| **Modo headless só imprime a última mensagem** (o resumo da Fase 1 não aparecia no log) | O resumo foi extraído do transcript da sessão. Os logs completos estão em `reports/logs/`. |
| **Datas naive x aware** ao trocar `datetime.utcnow()` | O playbook P13 recomenda um helper `utcnow()` que devolve UTC *naive*, compatível com as colunas `DateTime` existentes, para que as comparações continuem válidas. |

---

## C) Resultados

A skill rodou nos 3 projetos com o Claude Code 2.1.332, em modo headless. Primeiro foi `/refactor-arch`, que
executa as Fases 1 e 2 e para. Depois de revisar o relatório, retomei a sessão com a confirmação, que dispara a Fase 3.
A transcrição de cada execução está em `reports/logs/project-N-skill-run.md`.

Além da validação que a própria skill faz, rodei um **smoke test independente** com as mesmas requisições
contra o código original (commit `6d1ce62`) e contra o refatorado. O resultado está em `reports/logs/project-N-smoke-comparison.txt`.

### Resumo das auditorias (Fase 2)

| Projeto | CRITICAL | HIGH | MEDIUM | LOW | Total | Problemas da análise manual detectados |
|---|---|---|---|---|---|---|
| 1 — code-smells-project | 6 | 5 | 4 | 5 | **20** | 14/14 |
| 2 — ecommerce-api-legacy | 5 | 4 | 4 | 4 | **17** | 11/11 |
| 3 — task-manager-api | 4 | 3 | 5 | 5 | **17** | 10/10 |

Destaques:

- **Projeto 1.** A skill encontrou 18 locais de SQL injection, o `/admin/query` que executa SQL arbitrário, e a senha e a `SECRET_KEY`
  sendo devolvidas pela API. Classificou a arquitetura como *flat pseudo-layered*: os nomes são MVC, mas as camadas são falsas.
- **Projeto 2.** Ela reconheceu explicitamente que **não há SQL injection**, porque as queries já são parametrizadas. Não inventou findings
  e se concentrou na God Class, na falta de transação, no N+1 e no callback hell.
- **Projeto 3.** Mesmo com o projeto já organizado em pastas, a skill mostrou que `services/` e `utils/` estavam mortos, que as rotas
  reimplementavam `Task.is_overdue()` 6 vezes, e detectou as **APIs deprecated** (`datetime.utcnow()` e `Query.get()`, cerca de 30 ocorrências).

### Antes e depois da estrutura

**Projeto 1 — code-smells-project** (de 4 arquivos para MVC por domínio)

```
ANTES                                   DEPOIS
code-smells-project/                    code-smells-project/
├── app.py         config+rotas+admin   ├── app.py                 entry point (python app.py)
├── controllers.py validação+regras+SQL ├── .env.example
├── models.py      SQL de 4 domínios    └── src/
├── database.py    conexão global           ├── app.py             composition root: create_app()
└── requirements.txt                        ├── config/settings.py env vars, sem segredo literal
                                            ├── database.py        conexão por request (flask.g), FKs, seed com hash
                                            ├── models/            produto, usuario, pedido, sistema (SQL parametrizado)
                                            ├── services/          pedido, relatorio (faixas de desconto), notificacao
                                            ├── controllers/       produto, usuario, pedido, relatorio, sistema
                                            ├── views/             Blueprints: só a tabela de rotas
                                            ├── middlewares/       error_handler.py, auth.py (X-Admin-Token)
                                            └── utils/             errors, validators, security (scrypt)
```

**Projeto 2 — ecommerce-api-legacy** (a God Class vira camadas com injeção de dependência)

```
ANTES                                   DEPOIS
src/                                    src/
├── app.js         boot                 ├── server.js       entry point (npm start)
├── AppManager.js  DB+rotas+pagamento   ├── app.js          composition root createApp({config, db, logger})
└── utils.js       config+cache+crypto  ├── config/         env vars
                                        ├── database/       connection.js (promises + transação serializada), schema.js (FK CASCADE)
                                        ├── models/         user, course, enrollment, payment, auditLog
                                        ├── services/       checkout, financialReport, paymentGateway, passwordHasher (scrypt)
                                        ├── controllers/    checkout, report, user
                                        ├── views/          checkoutRoutes, reportRoutes, userRoutes
                                        ├── middlewares/    asyncHandler, errorHandler
                                        └── utils/          errors, validators, cache, logger
```

**Projeto 3 — task-manager-api** (de camadas parciais para MVC completo)

```
ANTES                                   DEPOIS
├── app.py      config+app global       ├── app.py      entry point (mantém `from app import app, db` do seed)
├── database.py                         ├── seed.py     usa create_app(), senhas com hash
├── seed.py                             ├── .env.example
├── models/     task, user, category    └── src/
├── routes/     rotas gordas                ├── app.py            composition root
├── services/   notification (morto)        ├── config/settings.py
└── utils/      helpers (morto)             ├── database.py
                                            ├── models/           task_model (is_overdue), user_model (hash), category_model
                                            ├── services/         report_service (agregações GROUP BY)
                                            ├── controllers/      task, user, category, report, health
                                            ├── views/            uma Blueprint por domínio (categorias saíram de report_routes)
                                            ├── middlewares/      error_handler.py
                                            └── utils/            constants, validators, errors, security, time (utcnow)
```

### Mudanças intencionais de comportamento (todas por segurança ou integridade)

| Projeto | Mudança |
|---|---|
| 1 | `senha` removida de `GET /usuarios[/<id>]`. `secret_key`/`db_path`/`debug` removidos do `/health`. `/admin/*` exigem `X-Admin-Token` e o `/admin/query` aceita só um `SELECT`. Entrada inválida passou de 500 para 400. Exclusão de produto virou soft delete, com as mesmas respostas. |
| 2 | Excluir um usuário remove junto as matrículas e os pagamentos dele (antes ficavam órfãos), e a mensagem de resposta não admite mais "banco sujo". Entrada inválida dá 400 em vez de derrubar o processo. O cartão aparece mascarado no log. |
| 3 | `password` removido das respostas de usuário. Entrada inválida passou de 500 para 400. Erros do framework agora vêm em JSON. |

**Pendências declaradas.** A AP06 nos projetos 2 e 3 depende de criar um sistema de autenticação, que é uma *feature* e
não uma refatoração. O mesmo vale para o token falso de login do projeto 3. A regra de escopo do P06 manda reportar
essas pendências em vez de quebrar o contrato dos endpoints públicos.

### Logs: aplicações rodando após a refatoração

Trechos de `reports/logs/project-N-smoke-comparison.txt`:

```
# Projeto 1 — python app.py / flask run (refatorado)            26 requisições: 21 idênticas, 5 diferenças intencionais
SAME: GET    /produtos                    -> 200 | {dados:[{ativo,categoria,criado_em,descricao,estoque,id,nome,preco}],sucesso}
SAME: POST   /pedidos                     -> 201 | {dados:{pedido_id:int,total:float},mensagem:str,sucesso:bool}
SAME: GET    /pedidos                     -> 200 | {dados:[{...,itens:[{preco_unitario,produto_id,produto_nome,quantidade}],...}],sucesso}
ORIG: GET    /usuarios                    -> 200 | {dados:[{criado_em,email,id,nome,senha,tipo}],sucesso}
REFA: GET    /usuarios                    -> 200 | {dados:[{criado_em,email,id,nome,tipo}],sucesso}      ← senha removida
ORIG: POST   /admin/query                 -> 200 | {dados:[{n:int}],sucesso:bool}
REFA: POST   /admin/query                 -> 403 | {erro:str}                                           ← exige X-Admin-Token

# Projeto 2 — npm start (refatorado): "INFO LMS API rodando na porta 3101..."   9 requisições: 6 idênticas
INFO Processando cartão **** **** **** 4444 (valor 497, gateway não configurado)   ← antes: número completo + pk_live
SAME: POST   /api/checkout                -> 200 | {enrollment_id:int,msg:str}
SAME: POST   /api/checkout                -> 400 | text:Pagamento recusado
SAME: POST   /api/checkout                -> 404 | text:Curso não encontrado
Relatório financeiro (mesma sequência, ordenado por curso) — ORIGINAL e REFATORADO idênticos:
[{"course":"Clean Architecture","revenue":997,"students":[{"student":"Leonan","paid":997}]},
 {"course":"Docker","revenue":497,"students":[{"student":"Gui","paid":497}]}]

# Projeto 3 — python seed.py && python app.py (refatorado)       29 requisições: 25 idênticas, 4 = campo password removido
Seed concluído com sucesso! 3 usuários / 4 categorias / 10 tasks
SAME: GET    /tasks                       -> 200 | [{...,overdue:bool,...,user_name:str}]
SAME: GET    /reports/summary             -> 200 | {generated_at,overdue,overview,recent_activity,tasks_by_priority,tasks_by_status,user_productivity}
SAME: DELETE /users/3                     -> 200 | {message:str}
```

As diferenças restantes do projeto 2 são a ordem do relatório, que passou a ser determinística (antes dependia da
ordem em que os callbacks terminavam), e o cascade ao excluir um usuário.

### Checklist de validação

| Item | P1 | P2 | P3 |
|---|---|---|---|
| **Fase 1:** Linguagem detectada corretamente | ✅ Python | ✅ JavaScript/Node 20 | ✅ Python 3.13 |
| Framework detectado corretamente | ✅ Flask 3.1.1 | ✅ Express 4.x | ✅ Flask 3.0.0 + Flask-SQLAlchemy |
| Domínio descrito corretamente | ✅ E-commerce | ✅ LMS com checkout | ✅ Task Manager |
| Nº de arquivos condiz com a realidade | ✅ 4 | ✅ 3 | ✅ 15 (3 `__init__` vazios) |
| **Fase 2:** Relatório segue o template | ✅ | ✅ | ✅ |
| Cada finding tem arquivo e linhas exatos | ✅ | ✅ | ✅ |
| Ordenado CRITICAL → LOW | ✅ | ✅ | ✅ |
| Mínimo de 5 findings | ✅ 20 | ✅ 17 | ✅ 17 |
| APIs deprecated (se aplicável) | ✅ verificado, nenhuma | ✅ verificado, nenhuma | ✅ `utcnow`, `Query.get` |
| Pausa e pede confirmação | ✅ | ✅ | ✅ |
| **Fase 3:** Estrutura MVC | ✅ | ✅ | ✅ |
| Config extraída (sem hardcoded) | ✅ | ✅ | ✅ |
| Models abstraem dados | ✅ | ✅ | ✅ |
| Views/Routes separadas | ✅ | ✅ | ✅ |
| Controllers concentram o fluxo | ✅ | ✅ | ✅ |
| Error handling centralizado | ✅ | ✅ | ✅ |
| Entry point claro | ✅ `app.py` → `src/app.py` | ✅ `src/server.js` → `src/app.js` | ✅ `app.py` → `src/app.py` |
| Aplicação inicia sem erros | ✅ | ✅ | ✅ |
| Endpoints originais respondem | ✅ 19/19 | ✅ 3/3 | ✅ 22/22 |

### Como a skill se comportou em stacks diferentes

- **Monolito Python (P1).** Fez o split completo por domínio. Escolheu soft delete de produto para não quebrar os pedidos
  que já existem, e testou o rollback da transação forçando um pedido acima do estoque.
- **Node/Express (P2).** Trocou o `sqlite3` de callbacks por um wrapper de promises com **fila de transações serializada**,
  porque o banco em memória é uma única conexão compartilhada. Testou 20 checkouts em paralelo. Manteve `node src/app.js`
  funcionando além do `npm start`.
- **Projeto parcialmente organizado (P3).** Não começou do zero: reaproveitou os models do SQLAlchemy, moveu as regras para eles,
  criou os controllers que faltavam e separou categorias em um domínio próprio. Removeu o código morto (`helpers.py`,
  `notification_service.py`) e as dependências não usadas. Fez `python-dotenv`, que já estava declarado, passar a ser usado.
- **Atrito com o ambiente.** Esta máquina tem `PORT=8080` exportado globalmente. Nos projetos Flask, a skill percebeu isso e usou
  `APP_PORT`, para que `python app.py` continue na porta 5000. No projeto 2, a porta 3000 estava ocupada por outro processo,
  então ela validou na 3100 sem matar o processo alheio, como manda o `validation-guide.md`.
- **Confirmação.** Nos 3 projetos, nenhum arquivo de código foi alterado antes do "y". O `git status` após a Fase 2 mostrava
  apenas o relatório novo.

---

## D) Como Executar

### Pré-requisitos

- [Claude Code](https://code.claude.com/docs) instalado e autenticado (`claude --version`; usei a 2.1.332)
- Python 3.10+ (testado com 3.13), com `venv`
- Node.js 18+ (testado com 20.19) e npm
- `curl` (para os smoke tests)

### Executar a skill

A skill fica em `.claude/skills/refactor-arch/` dentro de cada projeto. Para usá-la em um novo projeto, basta copiar a pasta.

```bash
# Projeto 1
cd code-smells-project
claude "/refactor-arch ../reports/audit-project-1.md"
#   → imprime a Fase 1, imprime e salva o relatório da Fase 2 e pergunta: Proceed with refactoring (Phase 3)? [y/n]
#   → responda "y" para refatorar e validar

# Projeto 2
cd ../ecommerce-api-legacy
claude "/refactor-arch ../reports/audit-project-2.md"

# Projeto 3
cd ../task-manager-api
claude "/refactor-arch ../reports/audit-project-3.md"
```

Sem argumento (`claude "/refactor-arch"`), o relatório é salvo em `reports/audit-report.md` dentro do projeto.

Também é possível rodar em modo headless (foi assim que gerei os logs deste repositório):

```bash
SID=$(python3 -c "import uuid; print(uuid.uuid4())")
claude -p "/refactor-arch ../reports/audit-project-1.md" --session-id $SID \
  --permission-mode acceptEdits --add-dir ../reports \
  --allowedTools Read Glob Grep Write "Bash(find:*)" "Bash(wc:*)" "Bash(ls:*)" "Bash(grep:*)" "Bash(cat:*)"
# Fases 1 e 2 (somente leitura). Revise o relatório e então confirme:
claude -p "y" --resume $SID --permission-mode acceptEdits --add-dir ../reports \
  --allowedTools Read Glob Grep Write Edit Bash
```

### Validar a refatoração manualmente

```bash
# Projeto 1 — http://localhost:5000
cd code-smells-project && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
curl localhost:5000/health && curl localhost:5000/produtos && curl localhost:5000/pedidos

# Projeto 2 — http://localhost:3000 (requisições de exemplo em api.http)
cd ecommerce-api-legacy && npm install && npm start
curl -X POST localhost:3000/api/checkout -H 'Content-Type: application/json' \
  -d '{"usr":"Ana","eml":"ana@x.com","pwd":"senhaforte","c_id":2,"card":"4111222233334444"}'
curl localhost:3000/api/admin/financial-report

# Projeto 3 — http://localhost:5000
cd task-manager-api && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py && .venv/bin/python app.py
curl localhost:5000/tasks && curl localhost:5000/reports/summary && curl localhost:5000/categories
```

As variáveis de ambiente opcionais estão documentadas no `.env.example` de cada projeto: `SECRET_KEY`, `APP_PORT`/`APP_HOST`
e `FLASK_DEBUG` nos projetos Flask, `PORT` no projeto Node e `ADMIN_TOKEN` para os endpoints `/admin/*` do projeto 1.
Sem elas, a aplicação sobe com defaults seguros para desenvolvimento, nas mesmas portas originais (5000/3000).

Para chamar os endpoints administrativos do projeto 1, use `ADMIN_TOKEN=meu-token .venv/bin/python app.py` e envie o header
`X-Admin-Token: meu-token`. Sem o token configurado, eles respondem 403 (fail-closed).

### Reproduzir a validação independente

Os arquivos `reports/logs/project-N-smoke-comparison.txt` foram gerados assim: o mesmo smoke test (stdlib Python)
roda contra o código **original** (`git archive 6d1ce62`) e contra o **refatorado**, ambos com banco novo, e as
respostas são comparadas por status e forma (chaves).
