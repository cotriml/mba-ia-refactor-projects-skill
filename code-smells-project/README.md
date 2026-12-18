# code-smells-project

API de E-commerce em Python/Flask usada como entrada do desafio `refactor-arch`.

## Como rodar

```bash
pip install -r requirements.txt
python app.py
```

A aplicação sobe em `http://127.0.0.1:5000`. O banco SQLite (`loja.db`) é criado automaticamente no primeiro boot, já com produtos e usuários de exemplo (senhas armazenadas com hash).

### Configuração

Toda a configuração vem de variáveis de ambiente — veja `.env.example`. As principais:

| Variável | Padrão | Uso |
|---|---|---|
| `SECRET_KEY` | aleatória a cada boot | chave do Flask |
| `FLASK_DEBUG` | `false` | debugger do Werkzeug (somente desenvolvimento) |
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `5000` | endereço do servidor |
| `DATABASE_PATH` | `loja.db` | arquivo SQLite |
| `CORS_ORIGINS` | `http://localhost:5000,http://127.0.0.1:5000` | origens permitidas (`*` libera todas) |
| `ADMIN_TOKEN` | vazio (rotas `/admin/*` desabilitadas) | enviado no header `X-Admin-Token` |
| `SEED_ADMIN_PASSWORD` | vazio (senha aleatória) | senha do usuário `admin@loja.com` criado no seed |

## Arquitetura (MVC)

```
app.py              # entry point (python app.py)
src/
  app.py            # create_app(): composition root
  config/           # settings a partir de variáveis de ambiente
  database.py       # conexão por requisição, schema e seed
  models/           # acesso a dados (SQL parametrizado) e regras de cada entidade
  services/         # casos de uso entre entidades (pedido, relatório, notificações)
  controllers/      # fluxo HTTP: valida → chama model/service → responde
  views/            # Blueprints: tabela de rotas
  middlewares/      # tratamento de erros centralizado, guarda de admin
  utils/            # erros tipados, validadores, hashing de senha
```
