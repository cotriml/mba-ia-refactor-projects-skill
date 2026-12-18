class AppError extends Error {
  constructor(message, statusCode = 400) {
    super(message);
    this.name = this.constructor.name;
    this.statusCode = statusCode;
  }
}

class ValidationError extends AppError {
  constructor(message = 'Bad Request') { super(message, 400); }
}

class PaymentDeniedError extends AppError {
  constructor(message = 'Pagamento recusado') { super(message, 400); }
}

class NotFoundError extends AppError {
  constructor(message = 'Não encontrado') { super(message, 404); }
}

module.exports = { AppError, ValidationError, PaymentDeniedError, NotFoundError };
