const { PAYMENT_STATUS } = require('../models/paymentModel');

// Fake gateway rule kept from the legacy code: cards starting with "4" are approved.
const APPROVED_CARD_PREFIX = '4';
const VISIBLE_CARD_DIGITS = 4;

const maskCard = (cardNumber) => `**** **** **** ${String(cardNumber).slice(-VISIBLE_CARD_DIGITS)}`;

function createPaymentGateway({ apiKey, logger }) {
  return {
    /** Returns PAYMENT_STATUS.PAID or PAYMENT_STATUS.DENIED. */
    charge({ cardNumber, amount }) {
      // `apiKey` would authenticate against the real gateway; it is never logged.
      logger.info(`Processando cartão ${maskCard(cardNumber)} (valor ${amount}, gateway ${apiKey ? 'configurado' : 'não configurado'})`);
      return cardNumber.startsWith(APPROVED_CARD_PREFIX) ? PAYMENT_STATUS.PAID : PAYMENT_STATUS.DENIED;
    },
  };
}

module.exports = { createPaymentGateway, maskCard };
