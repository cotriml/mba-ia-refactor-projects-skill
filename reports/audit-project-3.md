================================
ARCHITECTURE AUDIT REPORT
================================
Project: task-manager-api
Stack:   Python 3.13 + Flask 3.0.0 (Flask-SQLAlchemy 3.1.1, SQLite)
Files:   15 analyzed | ~1158 lines of code
Date:    2026-12-17

## Summary
CRITICAL: 4 | HIGH: 3 | MEDIUM: 5 | LOW: 5

## Findings

### [CRITICAL] Hardcoded credentials / secrets (AP01)
File:
- app.py:11
- app.py:13
- services/notification_service.py:7-10
Description: Segredos escritos como literais no código: `app.config['SECRET_KEY'] = 'super-secret-key-123'`, credenciais SMTP `self.email_user = 'taskmanager@gmail.com'` / `self.email_password = 'senha123'`, e a connection string `'sqlite:///tasks.db'` fixa no código (sem possibilidade de override por ambiente).
Impact: Qualquer pessoa com acesso ao repositório obtém a chave de assinatura de sessão do Flask e a senha da conta de e-mail; rotacionar exige novo deploy; impossível ter configurações distintas para dev/teste/produção.
Recommendation: Criar módulo `config.py` que lê variáveis de ambiente (com `python-dotenv`, já declarado), fornecer `.env.example` e remover todos os segredos do código (P01).

### [CRITICAL] Insecure password storage (AP04)
File:
- models/user.py:29
- models/user.py:32
- seed.py:19
- seed.py:26
- seed.py:33
Description: Senhas armazenadas com hash MD5 sem salt: `hashlib.md5(pwd.encode()).hexdigest()` em `set_password` e comparação simples em `check_password` (`self.password == hashlib.md5(...)`, comparação não constante). O seed grava senhas triviais (`'1234'`, `'abcd'`, `'pass'`), e a regra de tamanho mínimo é 4 caracteres.
Impact: Um vazamento do `tasks.db` expõe todas as senhas — MD5 sem salt é revertido instantaneamente por rainbow tables; usuários com a mesma senha têm o mesmo hash.
Recommendation: Usar `werkzeug.security.generate_password_hash` / `check_password_hash` (já instalado com o Flask), com upgrade transparente do hash MD5 legado no login (P04).

### [CRITICAL] Sensitive data exposure (AP05)
File:
- models/user.py:16-25
- routes/user_routes.py:33
- routes/user_routes.py:85-86
- routes/user_routes.py:129
- routes/user_routes.py:209
Description: `User.to_dict()` inclui `'password': self.password` e é usado nas respostas de `GET /users/<id>`, `POST /users`, `PUT /users/<id>` e `POST /login` (`'user': user.to_dict()`), devolvendo o hash MD5 da senha ao cliente.
Impact: Qualquer cliente da API obtém os hashes de senha (reversíveis, ver AP04) de qualquer usuário apenas consultando `/users/<id>` — vazamento de credenciais / violação de LGPD.
Recommendation: Serializador público explícito sem o campo `password` (P05).

### [CRITICAL] Unprotected administrative / destructive endpoints (AP06)
File:
- routes/task_routes.py:225-238
- routes/user_routes.py:52
- routes/user_routes.py:71-72
- routes/user_routes.py:119-122
- routes/user_routes.py:134-151
- routes/report_routes.py:211-223
Description: Nenhum endpoint exige autenticação/autorização. `DELETE /users/<id>` apaga o usuário e todas as suas tasks; `DELETE /tasks/<id>` e `DELETE /categories/<id>` apagam registros sem qualquer verificação; `POST /users` aceita `role: 'admin'` do próprio payload (`role = data.get('role', 'user')`) e `PUT /users/<id>` permite alterar `data['role']` livremente — escalonamento de privilégio. O token retornado no login nunca é verificado.
Impact: Qualquer cliente anônimo pode apagar toda a base ou se promover a admin.
Recommendation: Proteger operações destrutivas/administrativas com verificação de papel/token administrativo vindo da configuração; nunca aceitar `role` privilegiado de cliente não autenticado (P06).

### [HIGH] Business logic in controllers / routes (Fat Controller) (AP07)
File:
- routes/task_routes.py:12-63
- routes/task_routes.py:86-154
- routes/task_routes.py:157-223
- routes/task_routes.py:274-299
- routes/user_routes.py:43-90
- routes/user_routes.py:93-132
- routes/user_routes.py:140-142
- routes/report_routes.py:13-101
- routes/report_routes.py:104-155
- routes/report_routes.py:157-223
Description: Os handlers fazem validação, regra de negócio, acesso a dados e serialização ao mesmo tempo: cálculo de "overdue" inline em vez de `Task.is_overdue()`, estatísticas e taxa de conclusão calculadas em loops no handler (`summary_report` com ~90 linhas), cascata de exclusão de tasks feita manualmente em `delete_user` (`for t in tasks: db.session.delete(t)`), validação reimplementada embora `utils/helpers.process_task_data` exista. O CRUD de categorias está dentro de `report_routes.py` (domínio errado).
Impact: Regras não podem ser reutilizadas nem testadas unitariamente; qualquer mudança de regra (ex.: definição de atraso) precisa ser feita em vários handlers.
Recommendation: Mover regras para métodos de model/serviço (`Task.is_overdue`, serviço de relatórios, validação por payload) e deixar controllers apenas orquestrando; separar categorias em controller/rotas próprios (P07, P03).

### [HIGH] Tight coupling / no dependency injection (AP09)
File:
- app.py:9-31
- seed.py:2
- routes/task_routes.py:2
- routes/user_routes.py:2
- routes/report_routes.py:2
- services/notification_service.py:5-15
Description: Não existe app factory/composition root: `app = Flask(__name__)` é criado no import, com config fixa e `db.create_all()` executado como efeito colateral do import (`with app.app_context(): db.create_all()`). `seed.py` depende do objeto global `from app import app, db`. As rotas importam `db` e executam consultas/commits diretamente. `NotificationService` instancia `smtplib.SMTP(self.email_host, ...)` com host fixo.
Impact: Impossível criar uma instância da app com outro banco para testes; importar `app` já toca o banco; componentes não podem ser substituídos (viola DIP).
Recommendation: `create_app(config)` como composition root, registro de blueprints dentro da factory, acesso a dados encapsulado em models/repositórios chamados pelos controllers (P08, P03).

### [HIGH] Insecure runtime configuration (AP11)
File:
- app.py:15
- app.py:34
- routes/user_routes.py:210
Description: `app.run(debug=True, host='0.0.0.0', port=5000)` liga o debugger do Werkzeug exposto em todas as interfaces; `CORS(app)` libera qualquer origem; o login devolve `'token': 'fake-jwt-token-' + str(user.id)`, um token trivialmente forjável.
Impact: Debugger do Werkzeug acessível na rede = execução remota de código; qualquer site pode chamar a API pelo navegador da vítima; o "token" pode ser forjado para qualquer id.
Recommendation: Flags `DEBUG`, `HOST`, `PORT` e `CORS_ORIGINS` vindas do ambiente com defaults seguros (debug off, `127.0.0.1`); token assinado com `SECRET_KEY` (P01, P06).

### [MEDIUM] N+1 queries / query-per-aggregate (AP12)
File:
- routes/task_routes.py:41-57
- routes/user_routes.py:22
- routes/report_routes.py:55-56
- routes/report_routes.py:163
- routes/task_routes.py:275-279
- routes/report_routes.py:15-28
Description: `GET /tasks` executa `User.query.get(t.user_id)` e `Category.query.get(t.category_id)` para cada task; `GET /users` acessa `len(u.tasks)` (lazy load por usuário); `summary_report` executa `Task.query.filter_by(user_id=u.id).all()` por usuário; `GET /categories` faz um `count()` por categoria; contagens por status/prioridade usam um `COUNT` por valor (`filter_by(status='pending').count()` ... `filter_by(priority=5).count()` — 9 queries no relatório).
Impact: Latência cresce linearmente com o volume de dados; `GET /tasks` com 1.000 tasks dispara ~2.001 queries.
Recommendation: Eager loading (`joinedload`/`selectinload`), agregações com `GROUP BY` (`func.count`) (P10).

### [MEDIUM] Missing or duplicated input validation (AP13)
File:
- routes/task_routes.py:113
- routes/task_routes.py:167-170
- routes/task_routes.py:182
- routes/task_routes.py:261
- routes/task_routes.py:264
- routes/report_routes.py:196-197
- routes/report_routes.py:180
- routes/user_routes.py:102-103
- routes/user_routes.py:124-125
- routes/task_routes.py:92-114
- routes/user_routes.py:54-72
Description: Comparações sem checagem de tipo: `priority < 1` com `"priority": "alta"` gera `TypeError` → 500; `len(data['title'])` com `title: null` → 500; `int(priority)` / `int(user_id)` em `/tasks/search` sem try → 500; `update_category` usa `'name' in data` sem verificar `if not data` → 500; `color` e `name` (update) e `active` não são validados (`is_valid_color` existe mas não é usado). A validação está duplicada entre create e update (tasks e users) enquanto `process_task_data` e `validate_email` em `utils/helpers.py` não são usados.
Impact: Entradas inválidas retornam 500 em vez de 400; regras divergentes entre create/update; dados inconsistentes (cor inválida, `active` não booleano, nome vazio).
Recommendation: Uma função de validação por payload (task, user, category) reutilizada em create/update, levantando erro de validação → 400 (P12).

### [MEDIUM] Duplicated code (AP14)
File:
- routes/task_routes.py:17-28
- routes/task_routes.py:30-39
- routes/task_routes.py:71-80
- routes/task_routes.py:283-287
- routes/user_routes.py:162-180
- routes/report_routes.py:34-37
- routes/report_routes.py:132-135
- routes/task_routes.py:275-279
- routes/report_routes.py:19-22
- routes/task_routes.py:296
- routes/report_routes.py:67
- routes/report_routes.py:151
- routes/user_routes.py:61
- routes/user_routes.py:106
Description: A serialização de task é montada à mão (`task_data['id'] = t.id ...`) apesar de `Task.to_dict()` existir; a regra "overdue" (`if t.due_date < datetime.utcnow(): if t.status != 'done' and t.status != 'cancelled'`) aparece em 6 lugares enquanto `Task.is_overdue()` (models/task.py:50-60) não é usado; contagens por status duplicadas entre `/tasks/stats` e `/reports/summary`; taxa de conclusão `round((done / total) * 100, 2)` repetida 3× apesar de `calculate_percentage` existir; regex de e-mail repetido 2× além de `utils/helpers.py:21`.
Impact: Correções precisam ser aplicadas N vezes; risco de divergência (ex.: mudar a definição de "atrasada" em um único endpoint).
Recommendation: Serializador/método de domínio único (`Task.is_overdue`, `to_dict`), serviço de estatísticas compartilhado (P07, P05).

### [MEDIUM] Broad / silent exception handling, leaked error details (AP15)
File:
- routes/task_routes.py:62
- routes/task_routes.py:137
- routes/task_routes.py:151
- routes/task_routes.py:204
- routes/task_routes.py:236
- routes/user_routes.py:87
- routes/user_routes.py:130
- routes/user_routes.py:149
- routes/report_routes.py:186
- routes/report_routes.py:207
- routes/report_routes.py:221
- utils/helpers.py:46
- utils/helpers.py:49
- utils/helpers.py:88
Description: `except:` nus e `except Exception as e:` espalhados em cada handler; `GET /tasks` envolve o handler inteiro em `try/except:` retornando `{'error': 'Erro interno'}`, engolindo qualquer bug; não existe handler de erro centralizado — cada rota repete try/rollback/jsonify.
Impact: Bugs ficam ocultos (inclusive `KeyboardInterrupt`/`SystemExit` capturados pelo `except:` nu); formato de erro inconsistente; código repetitivo.
Recommendation: Exceções de domínio (`NotFoundError`, `ValidationError`, `ConflictError`) + `errorhandler` centralizado registrado na factory, com rollback da sessão (P11).

### [MEDIUM] Deprecated / obsolete APIs (AP16)
File:
- models/task.py:15-16
- models/task.py:52
- models/user.py:14
- models/category.py:11
- routes/task_routes.py:31
- routes/task_routes.py:72
- routes/task_routes.py:215
- routes/task_routes.py:285
- routes/user_routes.py:172
- routes/report_routes.py:35
- routes/report_routes.py:42
- routes/report_routes.py:45
- routes/report_routes.py:71
- routes/report_routes.py:133
- utils/helpers.py:38
- services/notification_service.py:35
- seed.py:66-74
- routes/task_routes.py:42
- routes/task_routes.py:51
- routes/task_routes.py:67
- routes/task_routes.py:117
- routes/task_routes.py:122
- routes/task_routes.py:158
- routes/task_routes.py:188
- routes/task_routes.py:195
- routes/task_routes.py:227
- routes/user_routes.py:29
- routes/user_routes.py:94
- routes/user_routes.py:136
- routes/user_routes.py:155
- routes/report_routes.py:105
- routes/report_routes.py:192
- routes/report_routes.py:213
Description: `datetime.utcnow()` (depreciado desde Python 3.12; o projeto roda em 3.13) usado em defaults de colunas e em toda regra de data; `Model.query.get(id)` (API legada do Query do SQLAlchemy, emite `LegacyAPIWarning` no SQLAlchemy 2.x) usado em 16 pontos.
Impact: Warnings em runtime e quebra em upgrades futuros; `utcnow()` retorna datetime naive, fonte de bugs de fuso.
Recommendation: `datetime.now(timezone.utc)` (mantendo armazenamento naive-UTC compatível com o SQLite existente) e `db.session.get(Model, id)` (P13).

### [LOW] Magic numbers / magic strings (AP18)
File:
- routes/task_routes.py:96
- routes/task_routes.py:99
- routes/task_routes.py:104
- routes/task_routes.py:110
- routes/task_routes.py:113
- routes/task_routes.py:177
- routes/task_routes.py:182
- routes/user_routes.py:64
- routes/user_routes.py:71
- routes/user_routes.py:115
- routes/user_routes.py:120
- routes/report_routes.py:129
- routes/report_routes.py:180
- models/task.py:39
- utils/helpers.py:110-116
Description: Limites (`len(title) < 3`, `> 200`, `len(password) < 4`, `priority < 1 or > 5`, `t.priority <= 2` = "alta prioridade"), listas de status/roles (`['pending', 'in_progress', 'done', 'cancelled']`, `['user', 'admin', 'manager']`) e cor padrão `'#000000'` repetidos como literais, enquanto `VALID_STATUSES`, `VALID_ROLES`, `MIN_TITLE_LENGTH` etc. estão declarados em `utils/helpers.py:110-116` e nunca usados.
Impact: Regras de negócio espalhadas e fáceis de divergir.
Recommendation: Constantes nomeadas no model correspondente (P15).

### [LOW] Poor naming (AP19)
File:
- routes/task_routes.py:16
- routes/user_routes.py:14
- routes/report_routes.py:24-28
- routes/report_routes.py:161
- models/category.py:14
- models/task.py:45
- utils/helpers.py:83
- seed.py:78
Description: Nomes crípticos para dados de domínio: `t`, `u`, `c`, `cat`, `d`, `td`, `p`, `p1`…`p5` (contagem por prioridade), `validate_priority(self, p)`.
Impact: Leitura e manutenção mais difíceis.
Recommendation: Nomes que revelem intenção (`task`, `user`, `category`, `count_by_priority`), sem alterar nomes de campos do payload (P15).

### [LOW] Unused imports, dead code, unused dependencies (AP20)
File:
- app.py:7
- routes/task_routes.py:7
- routes/user_routes.py:6
- routes/report_routes.py:7-8
- models/task.py:3
- models/task.py:38-48
- models/user.py:34-38
- utils/helpers.py:2-7
- utils/helpers.py:9-116
- services/notification_service.py:1-48
- requirements.txt:4-6
Description: Imports não usados (`import os, sys, json` em app.py; `json, os, sys, time` em task_routes; `hashlib, json` em user_routes; `format_date, calculate_percentage, json` em report_routes; `json` em models/task; `re, os, json, sys, math, hashlib` parcialmente não usados em helpers). Código morto: `Task.validate_status/validate_priority`, `User.is_admin`, quase todo `utils/helpers.py`, e o módulo `services/notification_service.py` inteiro nunca é importado (e guarda notificações em uma lista em memória `self.notifications = []`, estado mutável que seria perdido a cada restart). Dependências declaradas e não importadas: `marshmallow`, `requests`, `python-dotenv`.
Impact: Ruído, falsa impressão de que existem validações/serviços em uso, superfície de dependências maior.
Recommendation: Remover o que não é usado ou passar a usar o helper/dependência onde resolve um finding (ex.: `python-dotenv` no módulo de config) (P15).

### [LOW] `print`/`console.log` used as logging (AP21)
File:
- routes/task_routes.py:149
- routes/task_routes.py:153
- routes/task_routes.py:219
- routes/task_routes.py:234
- routes/user_routes.py:83
- routes/user_routes.py:89
- routes/user_routes.py:147
- services/notification_service.py:21
- services/notification_service.py:24
- utils/helpers.py:39-41
Description: Logs operacionais via `print(f"Task criada: {task.id} - {task.title}")`, `print(f"ERRO: {str(e)}")` etc.
Impact: Sem níveis, sem destino configurável, mistura com stdout.
Recommendation: Módulo `logging` com logger por módulo (P15).

### [LOW] Verbose / nested conditionals returning booleans (AP22)
File:
- models/task.py:38-43
- models/task.py:45-48
- models/task.py:50-60
- models/user.py:34-38
- utils/helpers.py:21-23
- utils/helpers.py:52-55
- routes/task_routes.py:30-39
Description: `if new_status in valid: return True else: return False`, `if self.role == 'admin': return True else: return False`, e o `is_overdue` com 3 níveis de `if` aninhados que poderiam ser uma única expressão booleana.
Impact: Código mais longo e difícil de ler.
Recommendation: Retornar a expressão booleana diretamente / guard clauses (P15).

## Deprecated APIs
- `datetime.utcnow()` at models/task.py:15-16, 52; models/user.py:14; models/category.py:11; routes/task_routes.py:31, 72, 215, 285; routes/user_routes.py:172; routes/report_routes.py:35, 42, 45, 71, 133; utils/helpers.py:38; services/notification_service.py:35; seed.py:66-74 → `datetime.now(timezone.utc)` (see AP16)
- `Model.query.get(id)` at routes/task_routes.py:42, 51, 67, 117, 122, 158, 188, 195, 227; routes/user_routes.py:29, 94, 136, 155; routes/report_routes.py:105, 192, 213 → `db.session.get(Model, id)` (see AP16)
- `Model.query.filter_by(...)` legacy Query API throughout routes → `db.session.execute(db.select(...))` (LOW-risk modernization)

## Architecture Notes
- Estilo atual: **parcialmente em camadas** — existem `models/`, `routes/`, `services/`, `utils/`, mas as rotas concentram validação, regra de negócio (overdue, estatísticas, cascata de exclusão) e acesso a dados; `services/` e `utils/` não são usados por nenhuma rota.
- AP02 verificado — nenhuma SQL injection: todo acesso é via ORM com parâmetros vinculados (`Task.title.like(f'%{query}%')` é bind parameter, não interpolação de SQL).
- AP10 verificado — exclusões são feitas na mesma sessão/commit; o ORM anula `category_id` das tasks ao excluir categoria. A cascata user→tasks, porém, está codificada no handler e não no relacionamento (ver AP07).
- Pontos de acoplamento: objeto global `app` criado no import (usado por `seed.py`), `db` importado direto pelas rotas, config/segredos fixos em `app.py`.
- Alvo MVC: `config.py` + `create_app()`; `models/` com regras de domínio (overdue, validação, hash de senha, serialização pública); `controllers/` por domínio (tasks, users, categories, reports) orquestrando; `routes/` (views) apenas mapeando URL → controller; `errors.py` com handler centralizado; `app.py` como shim mantendo `python app.py` e `from app import app, db` para o seed.

================================
Total: 17 findings
================================
