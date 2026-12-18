const { createModels } = require('../models');
const { PAYMENT_STATUS } = require('../models/paymentModel');
const { NotFoundError, PaymentDeniedError } = require('../utils/errors');

function createCheckoutService({ db, models, paymentGateway, passwordHasher, cache }) {
  return {
    /**
     * Enrolls a (possibly new) user in an active course after charging the card.
     * User creation, enrollment, payment and audit log are written atomically.
     */
    async checkout({ name, email, password, courseId, cardNumber }) {
      const course = await models.courses.findActiveById(courseId);
      if (!course) throw new NotFoundError('Curso não encontrado');

      const status = paymentGateway.charge({ cardNumber, amount: course.price });
      if (status !== PAYMENT_STATUS.PAID) throw new PaymentDeniedError('Pagamento recusado');

      // Hash outside the transaction (scrypt is slow) and only when the user is new.
      const newPasswordHash = () => passwordHasher.hashPassword(password || passwordHasher.randomPassword());
      const knownUser = await models.users.findByEmail(email);
      const passwordHash = knownUser ? null : await newPasswordHash();

      const result = await db.transaction(async (tx) => {
        const txModels = createModels(tx);
        // Re-read inside the transaction: the user may have been created/deleted meanwhile.
        const user = await txModels.users.findByEmail(email);
        const userId = user
          ? user.id
          : await txModels.users.create({ name, email, passwordHash: passwordHash ?? await newPasswordHash() });
        const enrollmentId = await txModels.enrollments.create({ userId, courseId: course.id });
        await txModels.payments.create({ enrollmentId, amount: course.price, status });
        await txModels.auditLogs.record(`Checkout curso ${course.id} por ${userId}`);
        return { userId, enrollmentId };
      });

      cache.set(`last_checkout_${result.userId}`, course.title);
      return { enrollmentId: result.enrollmentId };
    },
  };
}

module.exports = { createCheckoutService };
