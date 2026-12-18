const { AppError } = require('../utils/errors');

const CLIENT_ERROR_MIN = 400;
const SERVER_ERROR_MIN = 500;

/** Central error middleware. Error bodies stay plain text, like the original API. */
function createErrorHandler({ logger }) {
  // eslint-disable-next-line no-unused-vars
  return (err, req, res, next) => {
    if (err instanceof AppError) return res.status(err.statusCode).send(err.message);

    // Errors raised by Express itself (e.g. malformed JSON body): no stack trace to the client.
    const status = err.status || err.statusCode;
    if (status >= CLIENT_ERROR_MIN && status < SERVER_ERROR_MIN) return res.status(status).send('Bad Request');

    logger.error(`${req.method} ${req.originalUrl} falhou`, err);
    return res.status(SERVER_ERROR_MIN).send('Erro interno do servidor');
  };
}

module.exports = { createErrorHandler };
