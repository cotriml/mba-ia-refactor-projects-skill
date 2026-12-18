================================
ARCHITECTURE AUDIT REPORT
================================
Project: code-smells-project
Stack:   Python 3 + Flask 3.1.1
Files:   4 analyzed | ~780 lines of code
Date:    2026-12-17

## Summary
CRITICAL: 6 | HIGH: 5 | MEDIUM: 4 | LOW: 5

## Findings

### [CRITICAL] Hardcoded credentials / secrets (AP01)
File:
- app.py:7
- controllers.py:289
- database.py:75-79
Description: A chave secreta do Flask está fixa no código: `app.config["SECRET_KEY"] = "minha-chave-super-secreta-123"`, e o mesmo valor está repetido como literal na resposta do health check (`"secret_key": "minha-chave-super-secreta-123"`). O seed também cria um administrador com credencial fixa e conhecida (`("Admin", "admin@loja.com", "admin123", "admin")`).
Impact: Qualquer pessoa com acesso ao repositório (ou ao `/health`) tem a chave usada para assinar sessões/cookies e consegue forjá-los. A conta admin com senha `admin123` pode ser usada em qualquer ambiente criado pelo seed. Trocar a chave exige um novo deploy.
Recommendation: Criar um módulo de configuração que lê `SECRET_KEY`, `DB_PATH`, `DEBUG` etc. de variáveis de ambiente, com um `.env.example`, sem nenhum segredo no código. A senha do admin do seed também deve vir do ambiente ou ser gerada (P01).

### [CRITICAL] SQL / query injection (AP02)
File:
- models.py:28
- models.py:47-50
- models.py:57-61
- models.py:68
- models.py:92
- models.py:109-111
- models.py:126-129
- models.py:140
- models.py:148-151
- models.py:155
- models.py:157-166
- models.py:174
- models.py:188
- models.py:192
- models.py:220
- models.py:224
- models.py:279-281
- models.py:289-299
Description: Praticamente todas as queries são montadas por concatenação de strings com dados da requisição. Exemplos: o login usa `"SELECT * FROM usuarios WHERE email = '" + email + "' AND senha = '" + senha + "'"`, a criação de produto usa `"INSERT INTO produtos (...) VALUES ('" + nome + "', '" + descricao + "', ..."`, e a busca usa `" AND (nome LIKE '%" + termo + "%' OR descricao LIKE '%" + termo + "%')"` e `" AND categoria = '" + categoria + "'"`. Em `criar_pedido`, `item["produto_id"]` e `item["quantidade"]` vêm do JSON sem conversão de tipo e também são concatenados.
Impact: Um e-mail `' OR '1'='1' --` no `/login` autentica como o primeiro usuário (o admin) sem senha. `GET /produtos/busca?q=' UNION SELECT ...` lê qualquer tabela, inclusive as senhas, e nomes de produto com apóstrofo simplesmente quebram (erro 500).
Recommendation: Usar queries parametrizadas (`cursor.execute("... WHERE email = ?", (email,))`) em todo o acesso a dados, com a busca dinâmica montada a partir de fragmentos fixos mais uma lista de parâmetros (P02).

### [CRITICAL] God Class / God File (AP03)
File:
- models.py:1-314
- controllers.py:1-292
- app.py:1-88
Description: Os nomes dos arquivos sugerem MVC, mas cada um mistura responsabilidades de vários domínios. `models.py` (314 linhas) junta SQL, mapeamento row→dict e regra de negócio (faixas de desconto em `relatorio_vendas`, models.py:256-262) para produtos, usuários, pedidos e relatórios. `controllers.py` (292 linhas) junta validação, notificações e SQL direto (`health_check` abre cursor em controllers.py:266-274) para cinco domínios. `app.py` junta configuração, registro de rotas, handlers administrativos com SQL (app.py:47-78) e o boot do servidor.
Impact: Nenhum domínio pode ser testado ou alterado isoladamente, porque mudar uma regra de pedido mexe no mesmo arquivo do login. A responsabilidade única (SRP) é violada em todos os arquivos.
Recommendation: Separar por camada e por domínio: `models/` (entidades + repositórios por domínio), `controllers/` (orquestração), `views/` ou `routes/` (Blueprints finos), `config.py` e uma app factory (P03, P07).

### [CRITICAL] Insecure password storage (AP04)
File:
- models.py:126-129
- models.py:109-111
- database.py:75-83
Description: As senhas são gravadas em texto puro (`"INSERT INTO usuarios (nome, email, senha, tipo) VALUES ('" + nome + "', '" + email + "', '" + senha + "', ...`) e comparadas em texto puro dentro do SQL (`... AND senha = '" + senha + "'`). O seed também insere `"admin123"`, `"123456"` e `"senha123"` sem hash.
Impact: Um vazamento do `loja.db` (ou o próprio `GET /usuarios`, ver AP05) expõe todas as senhas dos clientes, que costumam ser reutilizadas em outros serviços.
Recommendation: Usar hash adaptativo com salt via `werkzeug.security.generate_password_hash`/`check_password_hash` (já vem com o Flask), migrando de forma transparente no login as senhas legadas em texto puro (P04).

### [CRITICAL] Sensitive data exposure (AP05)
File:
- models.py:79-86
- models.py:95-102
- controllers.py:276-290
- controllers.py:161
- controllers.py:179
- controllers.py:182
Description: A serialização de usuário inclui o campo `"senha": row["senha"]`, devolvido por `GET /usuarios` e `GET /usuarios/<id>`. O `/health` devolve configuração interna: `"db_path": "loja.db"`, `"debug": True`, `"secret_key": "minha-chave-super-secreta-123"`. Os logs gravam e-mails de usuários em cada cadastro e tentativa de login (`print("Login falhou: " + email)`).
Impact: Qualquer cliente anônimo obtém a senha de todos os usuários com um único GET, além da chave secreta da aplicação. Dados pessoais vão parar nos logs (questão de LGPD).
Recommendation: Ter serializadores públicos explícitos sem `senha`, remover segredos e caminhos internos do `/health` e não registrar PII nos logs (P05).

### [CRITICAL] Unprotected administrative / destructive endpoints (AP06)
File:
- app.py:47-57
- app.py:59-78
Description: `POST /admin/reset-db` apaga todas as tabelas (`cursor.execute("DELETE FROM usuarios")` …) e `POST /admin/query` executa SQL arbitrário vindo do corpo (`query = dados.get("sql", "")` → `cursor.execute(query)`). Nenhum dos dois faz qualquer verificação de autenticação ou papel (role). A API como um todo também não tem camada de autenticação: `/relatorios/vendas` expõe o faturamento e `DELETE /produtos/<id>` é aberto.
Impact: Qualquer pessoa na rede pode destruir o banco inteiro ou ler/alterar qualquer dado (`{"sql": "DROP TABLE usuarios"}`). É execução remota de SQL sem autenticação.
Recommendation: Remover a execução de SQL do cliente. Proteger as rotas `/admin/*` com um token de administrador lido da configuração (header `X-Admin-Token`), desabilitadas quando o token não estiver configurado (P06).

### [HIGH] Business logic in controllers / routes (Fat Controller) (AP07)
File:
- controllers.py:28-54
- controllers.py:72-90
- controllers.py:198-201
- controllers.py:208-210
- controllers.py:242-250
- models.py:256-262
Description: Os controllers concentram regras de domínio: valores e limites de preço, estoque e nome, a lista de categorias válidas (`categorias_validas = ["informatica", "moveis", ...]`), a máquina de estados do pedido (`if novo_status not in ["pendente", "aprovado", ...]`) e os efeitos colaterais de notificação (`print("ENVIANDO EMAIL: Pedido ...")`, `print("NOTIFICAÇÃO: Pedido ... cancelado. Devolver estoque.")`, sendo que o estoque nunca é devolvido de fato). A regra de desconto do relatório (`if faturamento > 10000: desconto = faturamento * 0.1`) fica no meio do código SQL.
Impact: As regras não podem ser reaproveitadas nem testadas sem HTTP. A divergência já existe: criar e atualizar produto validam conjuntos diferentes de regras.
Recommendation: Levar as regras de produto e pedido (validação, transições de status, cálculo de total e desconto) para métodos de model/service e as notificações para um serviço de notificação. Os controllers ficam só com a orquestração (P07).

### [HIGH] Global mutable state (AP08)
File:
- database.py:4-11
Description: Há uma conexão SQLite global criada sob demanda com `global db_connection` e compartilhada entre threads com `sqlite3.connect(db_path, check_same_thread=False)`. O caminho do banco também é uma variável de módulo (`db_path = "loja.db"`).
Impact: Requisições concorrentes (o servidor de desenvolvimento do Flask usa threads) compartilham o mesmo cursor e a mesma transação, então um `commit` de uma requisição grava escritas parciais de outra. Também não dá para apontar os testes para outro banco.
Recommendation: Abrir uma conexão por requisição guardada em `flask.g`, fechada em `teardown_appcontext`, com o caminho do banco vindo da configuração da app factory (P08).

### [HIGH] Tight coupling / no dependency injection (AP09)
File:
- app.py:3-4
- app.py:6-30
- controllers.py:3
- controllers.py:266-274
- models.py:1
Description: Não existe app factory: `app = Flask(__name__)` e todas as rotas são registradas como efeito colateral da importação de `app.py`. Os controllers importam `get_db` e executam SQL direto (`cursor.execute("SELECT COUNT(*) FROM produtos")` no health check), e os handlers admin em `app.py` fazem o mesmo. Cada função de `models.py` chama a global `get_db()` em vez de receber a conexão.
Impact: Não é possível criar uma instância isolada da aplicação para teste nem trocar o banco. Qualquer importação de `app` já tem efeitos colaterais.
Recommendation: Criar uma composition root `create_app(config)` que registra Blueprints e o ciclo de vida do banco, com o acesso a dados concentrado em repositórios de model (P08 + P03).

### [HIGH] Missing transaction / referential integrity (AP10)
File:
- models.py:133-169
- models.py:65-70
- database.py:36-53
Description: `criar_pedido` valida o estoque em um loop (models.py:139-146) e grava em outro (models.py:154-166), sem transação explícita, sem rollback e sem a checagem de estoque na própria escrita. Se uma exceção acontece no meio (por exemplo, falta `item["quantidade"]`), sobram escritas parciais na conexão compartilhada, que serão gravadas pelo próximo `commit` de qualquer requisição. `deletar_produto` apaga o produto e deixa linhas órfãs em `itens_pedido`, e o DDL não declara nenhuma `FOREIGN KEY`.
Impact: Podem surgir pedidos sem itens, estoque baixado sem pedido ou estoque negativo sob concorrência, além de itens de pedido apontando para produtos que não existem mais ("Desconhecido").
Recommendation: Envolver o pedido em uma transação (`with conn:` / commit-rollback) dentro do model e fazer o decremento condicional (`UPDATE ... SET estoque = estoque - ? WHERE id = ? AND estoque >= ?`) (P09).

### [HIGH] Insecure runtime configuration (AP11)
File:
- app.py:8
- app.py:9
- app.py:88
Description: `app.config["DEBUG"] = True` e `app.run(host="0.0.0.0", port=5000, debug=True)` ativam o debugger do Werkzeug escutando em todas as interfaces. `CORS(app)` libera qualquer origem.
Impact: O debugger interativo do Werkzeug permite execução remota de código quando exposto. Com CORS aberto, qualquer site pode chamar a API a partir do navegador da vítima.
Recommendation: Ler `DEBUG`, `HOST`, `PORT` e `CORS_ORIGINS` de variáveis de ambiente, com padrões seguros (debug desligado, host `127.0.0.1`) (P01, P06).

### [MEDIUM] N+1 queries / query-per-aggregate (AP12)
File:
- models.py:177-200
- models.py:209-232
- models.py:139-141
- models.py:154-156
- models.py:239-254
Description: `get_pedidos_usuario` e `get_todos_pedidos` fazem uma query de itens por pedido e mais uma query de nome por item (`cursor3.execute("SELECT nome FROM produtos WHERE id = " + ...)`, dentro de dois loops aninhados). `criar_pedido` consulta o mesmo produto duas vezes por item. `relatorio_vendas` faz cinco queries separadas, uma `COUNT` por status, em vez de um único `GROUP BY`.
Impact: Listar N pedidos com M itens custa 1 + N + N·M queries, e a latência cresce linearmente com o histórico de pedidos.
Recommendation: Buscar os itens de todos os pedidos de uma vez com `JOIN produtos` e `WHERE pedido_id IN (...)`, agrupar em Python e consolidar o relatório com `SUM`/`COUNT` + `GROUP BY status` (P10).

### [MEDIUM] Missing or duplicated input validation (AP13)
File:
- controllers.py:26-54
- controllers.py:66-90
- controllers.py:113-121
- controllers.py:169-171
- controllers.py:195-201
- controllers.py:239-240
- controllers.py:150-158
Description: A validação de produto é copiada entre criar e atualizar, mas diverge: `atualizar_produto` não valida tamanho do nome nem categoria. Também falta checagem de tipo: `preco < 0` com `"preco": "abc"` levanta `TypeError` → 500. `login` e `atualizar_status_pedido` chamam `dados.get(...)` sem checar `if not dados` (corpo vazio → `AttributeError` → 500). Os itens de pedido não são validados (`item["produto_id"]` ausente → `KeyError` → 500, quantidade ≤ 0 é aceita). `float(preco_min)` inválido → 500. O cadastro de usuário não valida formato de e-mail nem unicidade.
Impact: Entrada inválida vira erro 500 em vez de 400, e quantidades negativas aumentam o estoque. As regras ficam inconsistentes entre os endpoints.
Recommendation: Uma função de validação por payload (produto, usuário, login, pedido, status), reaproveitada por criar e atualizar, levantando `ValidationError` → 400 (P12).

### [MEDIUM] Duplicated code (AP14)
File:
- models.py:12-21
- models.py:31-40
- models.py:304-313
- models.py:79-86
- models.py:95-102
- models.py:171-201
- models.py:203-233
- controllers.py:28-46
- controllers.py:72-90
Description: O mesmo mapeamento row→dict de produto (`"id": row["id"], "nome": row["nome"], ...`) aparece três vezes e o de usuário duas. `get_pedidos_usuario` e `get_todos_pedidos` são praticamente idênticos (só muda o `WHERE`). A validação de produto também está duplicada entre criar e atualizar.
Impact: Qualquer mudança de schema ou de regra precisa ser feita em vários lugares, e a divergência já aconteceu (AP13).
Recommendation: Um serializador por entidade (`produto_to_dict`, `usuario_public_dict`), um único `listar_pedidos(usuario_id=None)` e um validador compartilhado (P07 + P05).

### [MEDIUM] Broad / silent exception handling, leaked error details (AP15)
File:
- controllers.py:10-12
- controllers.py:21-22
- controllers.py:60-62
- controllers.py:95-96
- controllers.py:108-109
- controllers.py:125-126
- controllers.py:133-134
- controllers.py:143-144
- controllers.py:164-165
- controllers.py:185-186
- controllers.py:218-220
- controllers.py:226-227
- controllers.py:234-235
- controllers.py:254-255
- controllers.py:261-262
- controllers.py:291-292
- app.py:77-78
Description: Todos os handlers repetem `except Exception as e: return jsonify({"erro": str(e)}), 500`, devolvendo ao cliente a mensagem interna da exceção (inclusive erros de SQL do sqlite).
Impact: Vaza detalhes internos (estrutura das queries e das tabelas) que ajudam a explorar o AP02. São 17 blocos try/except duplicados, e erros de cliente (400) viram 500.
Recommendation: Exceções de domínio (`ValidationError`, `NotFoundError`) e handlers de erro centralizados com `app.register_error_handler`, devolvendo uma mensagem genérica no 500 e registrando o stack trace no log (P11).

### [LOW] Magic numbers / magic strings (AP18)
File:
- models.py:256-262
- controllers.py:47-50
- controllers.py:52
- controllers.py:242
- models.py:150
- models.py:247-253
- controllers.py:285-287
- app.py:88
Description: Faixas e taxas de desconto (`10000`, `0.1`, `5000`, `0.05`, `1000`, `0.02`), limites de nome (`< 2`, `> 200`), a lista de categorias e a lista de status como literais inline, a string de status `'pendente'` repetida no SQL, a versão e o ambiente fixos no health (`"versao": "1.0.0"`, `"ambiente": "producao"`) e a porta `5000`.
Impact: As regras ficam escondidas e espalhadas. Mudar um status ou uma faixa de desconto exige caçar literais pelo código.
Recommendation: Constantes nomeadas no model (`CATEGORIAS_VALIDAS`, `STATUS_PEDIDO`, `FAIXAS_DESCONTO`, `NOME_MIN/MAX`) e porta/versão vindas da configuração (P15).

### [LOW] Poor naming (AP19)
File:
- controllers.py:14
- controllers.py:56
- controllers.py:64
- controllers.py:98
- controllers.py:136
- controllers.py:160
- models.py:24
- models.py:187
- models.py:191
Description: Variáveis e parâmetros chamados `id` sombreiam o builtin do Python (`id = models.criar_produto(...)`, `def buscar_produto(id)`), e há cursores numerados (`cursor2`, `cursor3`) sem significado.
Impact: Prejudica a leitura e esconde o builtin `id()` dentro dessas funções.
Recommendation: Usar nomes que revelem a intenção (`produto_id`, `novo_id`, `itens_cursor`), mantendo os nomes de parâmetros de rota e de payload (P15).

### [LOW] Unused imports, dead code, unused dependencies (AP20)
File:
- database.py:2
- models.py:2
- controllers.py:268
Description: `import os` em `database.py` e `import sqlite3` em `models.py` nunca são usados. `cursor.execute("SELECT 1")` no health check é executado e o resultado é descartado.
Impact: Ruído e dependências implícitas enganosas.
Recommendation: Remover os imports não usados e o código morto (P15).

### [LOW] `print` used as logging (AP21)
File:
- app.py:56
- app.py:83-86
- controllers.py:8
- controllers.py:11
- controllers.py:57
- controllers.py:61
- controllers.py:106
- controllers.py:161
- controllers.py:179
- controllers.py:182
- controllers.py:208-210
- controllers.py:219
- controllers.py:248
- controllers.py:250
Description: Logs operacionais e notificações simuladas são feitos com `print`, por exemplo `print("ERRO CRITICO ao criar pedido: " + str(e))` e `print("ENVIANDO SMS: Seu pedido foi recebido!")`.
Impact: Não há níveis, timestamps nem como filtrar ou redirecionar a saída, e os erros não levam o stack trace.
Recommendation: Usar o módulo `logging` com um logger por módulo, e as notificações passando por um serviço que registra via logger (P15).

### [LOW] Verbose / nested conditionals (AP22)
File:
- controllers.py:200
- controllers.py:17-20
- controllers.py:139-142
- controllers.py:177-183
Description: A condição `if not itens or len(itens) == 0` é redundante, porque `not itens` já cobre a lista vazia. Há também `if x: return ... else: return ...` com `else` desnecessário após `return`.
Impact: Leitura mais difícil, sem ganho nenhum.
Recommendation: Usar guard clauses e simplificar as expressões booleanas (P15).

## Deprecated APIs
- AP16 checked — no deprecated API usage found (Flask 3.1.1 / flask-cors 5.0.1 / sqlite3: nenhum uso de `before_first_request`, `json_encoder`, `flask.escape`, `datetime.utcnow()` ou similares).

## Architecture Notes
- Estilo atual: **flat pseudo-layered**. Os arquivos `app.py`/`controllers.py`/`models.py` lembram MVC, mas cada um mistura várias responsabilidades e quatro domínios (produtos, usuários, pedidos, relatórios).
- Os principais pontos de acoplamento são a conexão SQLite global em `database.py` (usada diretamente por models, controllers e app), o registro de rotas como efeito colateral de importar `app.py` e os handlers admin com SQL dentro do entry point.
- Não existe nenhuma camada de autenticação ou autorização. O `/login` devolve os dados do usuário, mas nenhuma rota exige credencial.
- O MVC alvo é um pacote `app/` com `create_app()` e `config.py` (env vars); `models/` com repositórios parametrizados e regras de domínio por entidade; `controllers/` que orquestram e levantam exceções de domínio; `views/` com Blueprints finos que só mapeiam URL → controller; e `errors.py` com handlers centralizados. `app.py` fica como shim fino para manter `python app.py`.

================================
Total: 20 findings
================================
