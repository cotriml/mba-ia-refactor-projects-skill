# ecommerce-api-legacy

LMS API (com fluxo de checkout) em Node.js/Express usada como entrada do desafio `refactor-arch`.

## Como rodar

```bash
npm install
npm start
```

A aplicação sobe em `http://localhost:3000`. O banco SQLite é em memória e já carrega seeds automaticamente no boot.

Exemplos de requisições estão em `api.http`.

### Configuração

Toda configuração vem de variáveis de ambiente (veja `.env.example`): `PORT`, `DB_PATH`, `LOG_LEVEL`,
`PAYMENT_GATEWAY_KEY` e `SEED_USER_PASSWORD`. Nenhum segredo fica no código.

## Arquitetura (MVC)

```
src/
├── server.js        # entry point (npm start): config → banco → createApp → listen
├── app.js           # composition root: createApp({ config, db, logger })
├── config/          # settings lidas do ambiente
├── database/        # conexão sqlite3 promisificada (+ transações) e schema/seed
├── models/          # acesso a dados por entidade (SQL parametrizado)
├── services/        # casos de uso: checkout, relatório financeiro, gateway de pagamento, hash de senha
├── controllers/     # fluxo HTTP: valida entrada → chama service/model → monta resposta
├── views/           # rotas Express (somente tabela URL → controller)
├── middlewares/     # asyncHandler e tratamento central de erros
└── utils/           # erros tipados, validadores, cache, logger
```
