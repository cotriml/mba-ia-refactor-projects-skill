const { ValidationError } = require('./errors');

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+$/;

const isNonEmptyString = (value) => typeof value === 'string' && value.trim() !== '';

function parsePositiveInt(value) {
  const number = typeof value === 'string' && value.trim() !== '' ? Number(value) : value;
  if (!Number.isInteger(number) || number <= 0) throw new ValidationError();
  return number;
}

/** Validates POST /api/checkout. External field names (usr, eml, pwd, c_id, card) are kept. */
function validateCheckoutPayload(body) {
  const { usr, eml, pwd, c_id: courseId, card } = body || {};

  if (!isNonEmptyString(usr) || !isNonEmptyString(eml) || !isNonEmptyString(card)) {
    throw new ValidationError();
  }
  if (!EMAIL_PATTERN.test(eml)) throw new ValidationError();
  if (pwd !== undefined && pwd !== null && typeof pwd !== 'string') throw new ValidationError();

  return {
    name: usr,
    email: eml,
    password: pwd || null,
    courseId: parsePositiveInt(courseId),
    cardNumber: card,
  };
}

module.exports = { validateCheckoutPayload, parsePositiveInt };
