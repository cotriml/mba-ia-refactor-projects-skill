const config = require('./config');
const { createConnection } = require('./database/connection');
const { initDatabase } = require('./database/schema');
const { hashPassword } = require('./services/passwordHasher');
const { createLogger } = require('./utils/logger');
const { createApp } = require('./app');

async function main() {
  const logger = createLogger({ level: config.logLevel });
  const db = createConnection(config.dbPath);
  await initDatabase(db, { hashPassword, seedUserPassword: config.seedUserPassword });

  const app = createApp({ config, db, logger });
  app.listen(config.port, () => {
    logger.info(`LMS API rodando na porta ${config.port}...`);
  });
}

main().catch((err) => {
  console.error('Falha ao iniciar a aplicação', err);
  process.exit(1);
});
