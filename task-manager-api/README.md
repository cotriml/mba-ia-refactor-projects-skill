# task-manager-api

API de Task Manager em Python/Flask usada como entrada do desafio `refactor-arch`, já refatorada para uma arquitetura MVC (`src/models`, `src/controllers`, `src/views`, `src/services`, `src/middlewares`, `src/config`).

## Como rodar

```bash
pip install -r requirements.txt
cp .env.example .env   # opcional: ajuste SECRET_KEY, APP_HOST, APP_PORT, CORS_ORIGINS...
python seed.py
python app.py
```

A aplicação sobe em `http://localhost:5000` (configurável via `APP_HOST`/`APP_PORT`; debug desligado por padrão — use `FLASK_DEBUG=true` só localmente). O `seed.py` popula o banco SQLite (`instance/tasks.db`) com usuários, categorias e tasks de exemplo — **rode-o antes do primeiro boot**, caso contrário os endpoints vão retornar listas vazias.

## Estrutura

```
app.py                  entry point (python app.py)
seed.py                 dados de desenvolvimento
src/app.py              composition root: create_app()
src/config/             configuração via variáveis de ambiente
src/database.py         instância do SQLAlchemy + helper de commit
src/models/             entidades, regras de domínio, consultas e serialização pública
src/services/           casos de uso que cruzam entidades (relatórios/estatísticas)
src/controllers/        fluxo de cada requisição (validação → model/service → resposta)
src/views/              tabela de rotas (Blueprints)
src/middlewares/        tratamento centralizado de erros
src/utils/              constantes, validadores, erros tipados, hashing de senha, tempo
```
