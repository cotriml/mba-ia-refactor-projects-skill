================================
ARCHITECTURE AUDIT REPORT
================================
Project: ecommerce-api-legacy
Stack:   JavaScript (Node.js 20) + Express 4.x (sqlite3 5.x)
Files:   3 analyzed | ~180 lines of code
Date:    2026-12-17

## Summary
CRITICAL: 5 | HIGH: 4 | MEDIUM: 4 | LOW: 4

## Findings

### [CRITICAL] Hardcoded credentials / secrets (AP01)
File:
- src/utils.js:2-3
- src/utils.js:4
- src/utils.js:5
Description: O objeto `config` contém segredos de produção literais no código: `dbPass: "senha_super_secreta_prod_123"`, `paymentGatewayKey: "pk_live_1234567890abcdef"`, além de `dbUser: "admin_master"` e `smtpUser: "no-reply@fullcycle.com.br"`. A porta (`port: 3000`, linha 6) também é fixa, sem leitura de variável de ambiente.
Impact: Qualquer pessoa com acesso ao repositório obtém a chave live do gateway de pagamento e a senha do banco de produção; rotacionar exige novo deploy e o segredo permanece no histórico do git.
Recommendation: Criar módulo `src/config/index.js` que lê `process.env` (`PAYMENT_GATEWAY_KEY`, `DB_USER`, `DB_PASS`, `SMTP_USER`, `PORT`) com defaults seguros e não secretos, e adicionar `.env.example` (P01).

### [CRITICAL] God Class / God File (AP03)
File:
- src/AppManager.js:4-139
- src/AppManager.js:7
- src/AppManager.js:10-23
- src/AppManager.js:25-138
Description: A classe `AppManager` concentra todas as responsabilidades da aplicação: cria a conexão (`this.db = new sqlite3.Database(':memory:')`), define o schema e os seeds (`initDb()` com `CREATE TABLE`/`INSERT`), registra as rotas HTTP (`setupRoutes(app)` com `app.post('/api/checkout'...)`, `app.get('/api/admin/financial-report'...)`, `app.delete('/api/users/:id'...)`), executa SQL diretamente e implementa regras de negócio (aprovação de pagamento, criação automática de usuário, cálculo de receita).
Impact: Nenhuma parte pode ser testada isoladamente; qualquer mudança (ex.: trocar o gateway de pagamento) toca o mesmo arquivo que o schema e as rotas — violação direta de SRP e do padrão MVC.
Recommendation: Dividir em `config/`, `database/` (conexão + schema/seed), `models/` (User, Course, Enrollment, Payment, AuditLog), `services/` (checkout, relatório financeiro, pagamento), `controllers/` e `routes/`, com `app.js` como composition root (P03, P07).

### [CRITICAL] Insecure password storage (AP04)
File:
- src/utils.js:17-23
- src/AppManager.js:68-69
- src/AppManager.js:18
Description: A "criptografia" `badCrypto(pwd)` apenas repete os 2 primeiros caracteres de `Buffer.from(pwd).toString('base64')` e trunca em 10 caracteres — é uma codificação reversível, sem sal, que gera o mesmo "hash" para senhas com o mesmo prefixo. No checkout, quando o usuário não envia senha, é usado o default fixo `badCrypto(p || "123456")`. O seed grava a senha em texto puro: `INSERT INTO users (name, email, pass) VALUES ('Leonan', 'leonan@fullcycle.com.br', '123')`.
Impact: Um vazamento do banco expõe todas as senhas (base64 é decodificável trivialmente); colisões massivas (ex.: todas as senhas iniciadas por "se" geram o mesmo valor); usuários criados sem senha recebem uma senha conhecida publicamente.
Recommendation: Substituir por hash adaptativo com sal usando `crypto.scrypt` nativo do Node (formato `scrypt$salt$hash`), aplicar também no seed e não usar senha default previsível (P04).

### [CRITICAL] Sensitive data exposure (AP05)
File:
- src/AppManager.js:45
Description: O checkout registra em log o número completo do cartão e a chave do gateway: `console.log(\`Processando cartão ${cc} na chave ${config.paymentGatewayKey}\`)`.
Impact: Número de cartão (PAN) e chave live do gateway gravados em stdout/arquivos de log — violação direta de PCI-DSS e LGPD; qualquer pessoa com acesso aos logs pode reutilizar a chave.
Recommendation: Nunca logar PAN nem segredos; logar apenas o cartão mascarado (`**** **** **** 4444`) por meio de um logger central (P05).

### [CRITICAL] Unprotected administrative / destructive endpoints (AP06)
File:
- src/AppManager.js:80
- src/AppManager.js:131-137
Description: `GET /api/admin/financial-report` expõe nomes de alunos e valores pagos e `DELETE /api/users/:id` apaga qualquer usuário — ambos sem nenhuma verificação de autenticação ou autorização.
Impact: Qualquer cliente anônimo pode ler dados financeiros e pessoais de todos os alunos e apagar contas arbitrariamente.
Recommendation: Proteger as rotas administrativas/destrutivas com middleware de autorização baseado em um token de administrador vindo da configuração (`ADMIN_TOKEN`, header `Authorization: Bearer <token>`) (P06).

### [HIGH] Business logic in controllers / routes (Fat Controller) (AP07)
File:
- src/AppManager.js:28-78
- src/AppManager.js:43-48
- src/AppManager.js:66-75
- src/AppManager.js:80-129
Description: O handler de `/api/checkout` (50 linhas) decide a aprovação do pagamento (`let status = cc.startsWith("4") ? "PAID" : "DENIED"`), cria usuários automaticamente, grava matrícula, pagamento e auditoria. O handler do relatório agrega receita (`courseData.revenue += payment.amount`) e monta a estrutura de resposta dentro da rota.
Impact: Regras de pagamento e de relatório não podem ser reutilizadas nem testadas sem subir o servidor HTTP; a rota muda por múltiplos motivos.
Recommendation: Mover aprovação de pagamento para `PaymentService`/`Payment` model, o fluxo de checkout para `CheckoutService` e a agregação para `ReportService`; controllers apenas extraem a requisição e formatam a resposta (P07).

### [HIGH] Global mutable state (AP08)
File:
- src/utils.js:9-10
- src/utils.js:12-15
- src/utils.js:25
Description: Estado mutável em nível de módulo: `let globalCache = {};` mutado por `logAndCache` (`globalCache[key] = data`) a cada checkout, e `let totalRevenue = 0;` — ambos exportados (`module.exports = { ..., globalCache, totalRevenue }`).
Impact: Cache cresce indefinidamente (vazamento de memória: uma chave por usuário), é compartilhado entre requisições e impossível de isolar em testes; `totalRevenue` exportado por valor dá a falsa impressão de um contador compartilhado.
Recommendation: Substituir por um objeto de cache explícito, criado no composition root e injetado no serviço que o utiliza (P08).

### [HIGH] Tight coupling / no dependency injection (AP09)
File:
- src/AppManager.js:7
- src/AppManager.js:25-26
- src/app.js:8-10
Description: O construtor instancia a própria infraestrutura (`this.db = new sqlite3.Database(':memory:')`) e as rotas usam `this.db`/`self.db` diretamente; a aplicação é montada chamando `manager.initDb(); manager.setupRoutes(app);` — não existe app factory nem injeção de dependências.
Impact: Impossível trocar o banco por um de teste, ou testar controllers com repositórios fake; cada módulo depende de detalhes concretos (viola DIP).
Recommendation: Criar `createApp({ db })` como composition root; models recebem `db` por construtor e services recebem models por injeção (P08 + P03).

### [HIGH] Missing transaction / referential integrity in multi-step writes (AP10)
File:
- src/AppManager.js:50-61
- src/AppManager.js:69
- src/AppManager.js:133-135
Description: O checkout executa até 4 escritas sequenciais (`INSERT INTO users`, `INSERT INTO enrollments`, `INSERT INTO payments`, `INSERT INTO audit_logs`) sem `BEGIN/COMMIT/ROLLBACK`; uma falha em `payments` deixa matrícula sem pagamento. O `DELETE FROM users WHERE id = ?` não remove matrículas/pagamentos dependentes — a própria resposta admite: `"Usuário deletado, mas as matrículas e pagamentos ficaram sujos no banco."`. As tabelas não possuem `FOREIGN KEY`.
Impact: Dados inconsistentes: matrículas sem pagamento, pagamentos órfãos que continuam somando receita no relatório para alunos "Unknown".
Recommendation: Envolver o checkout em transação única no service (rollback em erro) e apagar usuário + matrículas + pagamentos em transação; declarar FKs no schema (P09).

### [MEDIUM] N+1 queries / query-per-aggregate (AP12)
File:
- src/AppManager.js:83
- src/AppManager.js:89-92
- src/AppManager.js:102-106
Description: O relatório executa 1 query de cursos, depois 1 query de matrículas por curso (`courses.forEach(c => this.db.all("SELECT * FROM enrollments WHERE course_id = ?"...`) e mais 2 queries por matrícula (`SELECT name, email FROM users WHERE id = ?` e `SELECT amount, status FROM payments WHERE enrollment_id = ?`).
Impact: Para C cursos e E matrículas são 1 + C + 2E queries; o tempo de resposta cresce linearmente com a base.
Recommendation: Uma única consulta com `LEFT JOIN` entre courses, enrollments, users e payments, agregada em memória no service (P10).

### [MEDIUM] Missing or duplicated input validation (AP13)
File:
- src/AppManager.js:29-35
- src/AppManager.js:46
- src/AppManager.js:132
Description: A única validação é `if (!u || !e || !cid || !cc) return res.status(400).send("Bad Request")`; não há checagem de tipo/formato. `card` enviado como número faz `cc.startsWith("4")` lançar `TypeError` dentro de um callback assíncrono do sqlite3; `c_id` e `:id` não são validados como inteiros; e-mail não tem formato validado.
Impact: Um único payload `{"card": 4111...}` lança exceção não capturada em callback e derruba o processo Node inteiro (negação de serviço trivial).
Recommendation: Função de validação dedicada ao payload de checkout (tipos string/inteiro, formato de e-mail) e do parâmetro `id`, retornando 400 (P12).

### [MEDIUM] Broad / silent exception handling, error details leaked (AP15)
File:
- src/AppManager.js:38
- src/AppManager.js:57
- src/AppManager.js:92-93
- src/AppManager.js:104-106
- src/AppManager.js:133-135
Description: Erros ignorados ou mal classificados: `if (err || !course) return res.status(404)` trata erro de banco como "não encontrado"; o callback do `audit_logs` recebe `(err)` e ignora; no relatório `(err, enrollments)` ignora `err` e acessa `enrollments.length` (crash se `undefined`); `(err, user)`/`(err, payment)` ignorados; o `DELETE` ignora `err` e responde sucesso sempre. Não há middleware central de erros.
Impact: Falhas de banco são silenciadas ou derrubam o processo; respostas de sucesso falsas; formato de erro inconsistente.
Recommendation: Promisificar o driver, propagar erros com `async/await` e tratar em um middleware de erro central com classes `AppError`/`NotFoundError`/`ValidationError` (P11).

### [MEDIUM] Callback hell / pyramid of doom (AP17)
File:
- src/AppManager.js:26
- src/AppManager.js:37-77
- src/AppManager.js:83-128
Description: O checkout aninha 6 níveis de callbacks (`db.get` → `db.get` → `db.run` → `db.run` → `db.run`), exigindo `const self = this` para alternar entre `this.lastID` e `self.db`. O relatório usa contadores manuais (`coursesPending--`, `enrPending--; if (enrPending === 0) ...`) para sincronizar callbacks, com lógica de finalização duplicada (linhas 95-99 e 118-122).
Impact: Código ilegível, caminhos de erro perdidos e risco de a resposta nunca ser enviada (request pendurado) ou de ordem não determinística do relatório.
Recommendation: Promisificar `db.run/get/all` (`util.promisify` / wrapper) e reescrever com `async/await` (P14).

### [LOW] Magic numbers / magic strings (AP18)
File:
- src/AppManager.js:46
- src/AppManager.js:68
- src/AppManager.js:108
- src/utils.js:6
- src/utils.js:19-22
Description: Regras de negócio como literais: prefixo de cartão aprovado `"4"`, senha default `"123456"`, status `"PAID"`/`"DENIED"` espalhados, porta `3000`, `10000` iterações e `substring(0, 10)` no "hash".
Impact: Regras ocultas e difíceis de alterar de forma consistente.
Recommendation: Constantes nomeadas (`PAYMENT_STATUS`, `APPROVED_CARD_PREFIX`) no model de pagamento e porta via config (P15).

### [LOW] Poor naming (AP19)
File:
- src/AppManager.js:4
- src/AppManager.js:29-33
- src/AppManager.js:89
- src/AppManager.js:102
- src/utils.js:17
Description: Variáveis crípticas `u, e, p, cid, cc`, `c`, `enr`; classe genérica `AppManager`; função `badCrypto`; arquivo `utils.js` que contém configuração e segredos.
Impact: Leitura e manutenção difíceis; nomes não revelam intenção.
Recommendation: Renomear internamente (`name, email, password, courseId, cardNumber`) mantendo os nomes externos do payload (`usr, eml, pwd, c_id, card`) (P15).

### [LOW] Unused imports, dead code, unused dependencies (AP20)
File:
- src/AppManager.js:2
- src/utils.js:2-3
- src/utils.js:5
- src/utils.js:10
- src/utils.js:25
Description: `totalRevenue` é importado em AppManager.js e nunca usado; `config.dbUser`, `config.dbPass` e `config.smtpUser` nunca são referenciados (SQLite em memória não usa credenciais); `globalCache` é exportado e nunca lido.
Impact: Ruído, falsa impressão de funcionalidades existentes e segredos inúteis no código.
Recommendation: Remover importações/exports não utilizados; manter na config apenas o que é usado (P15).

### [LOW] `print`/`console.log` used as logging (AP21)
File:
- src/AppManager.js:45
- src/utils.js:13
- src/app.js:13
Description: `console.log` usado como log operacional (`[LOG] Salvando no cache: ${key}`, boot, processamento de cartão) sem níveis nem possibilidade de silenciar.
Impact: Sem controle de nível/formato; já causou o vazamento descrito em AP05.
Recommendation: Pequeno módulo `logger` com níveis (info/warn/error) sobre `console`, nunca recebendo dados sensíveis (P15).

## Deprecated APIs
AP16 checked — no deprecated API usage found (no `new Buffer(`, `url.parse(`, `var`, `req.param()`, `res.send(status)` or `body-parser`). The callback-only use of `sqlite3` is reported under AP17 (promisify + `async/await`).

## Architecture Notes
- Estilo atual: **Monolith / God Class** — `src/AppManager.js` reúne conexão, schema, seeds, rotas, SQL e regras de negócio; `src/utils.js` mistura configuração com segredos, cache global e "crypto"; `src/app.js` é apenas o bootstrap.
- Pontos de acoplamento: `this.db` usado diretamente dentro dos handlers; `config` global importado por todos os módulos; rotas registradas como efeito colateral de `setupRoutes(app)`.
- Ponto positivo: todas as queries já são parametrizadas com `?` — **não há SQL injection (AP02)**; isso será preservado.
- Alvo MVC: `src/config/` (env), `src/database/` (conexão promisificada + schema/seed), `src/models/` (acesso a dados por entidade), `src/services/` (checkout, pagamento, relatório, cache), `src/controllers/`, `src/routes/` (views/rotas finas), `src/middlewares/` (auth admin, validação, erros), `src/app.js` (factory) + `src/server.js`/entry mantendo `npm start`.
- Contrato a preservar: `POST /api/checkout` (200 `{msg, enrollment_id}`, 400/404 texto), `GET /api/admin/financial-report` (200 `[{course, revenue, students:[{student, paid}]}]`), `DELETE /api/users/:id` (200 texto). A proteção admin (AP06) será a única mudança intencional de contrato.

================================
Total: 17 findings
================================
