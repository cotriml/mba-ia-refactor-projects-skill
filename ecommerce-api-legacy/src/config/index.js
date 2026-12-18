const crypto = require('crypto');

// Single source of configuration. Secrets never have a literal default.
module.exports = Object.freeze({
  port: Number(process.env.PORT) || 3000,
  dbPath: process.env.DB_PATH || ':memory:',
  logLevel: process.env.LOG_LEVEL || 'info',
  paymentGatewayKey: process.env.PAYMENT_GATEWAY_KEY || '',
  // Password of the seeded demo user; random (and unknown) unless provided.
  seedUserPassword: process.env.SEED_USER_PASSWORD || crypto.randomBytes(16).toString('hex'),
});
