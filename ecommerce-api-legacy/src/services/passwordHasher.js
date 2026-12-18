const crypto = require('crypto');
const { promisify } = require('util');

const scrypt = promisify(crypto.scrypt);
const KEY_LENGTH = 64;
const SALT_BYTES = 16;
const ALGORITHM = 'scrypt';

async function hashPassword(plain) {
  const salt = crypto.randomBytes(SALT_BYTES).toString('hex');
  const derived = await scrypt(String(plain), salt, KEY_LENGTH);
  return `${ALGORITHM}$${salt}$${derived.toString('hex')}`;
}

/** Used when a user is created without a password: nobody knows it, so it cannot be guessed. */
function randomPassword() {
  return crypto.randomBytes(SALT_BYTES).toString('hex');
}

module.exports = { hashPassword, randomPassword };
