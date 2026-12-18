const express = require('express');

const { createModels } = require('./models');
const passwordHasher = require('./services/passwordHasher');
const { createPaymentGateway } = require('./services/paymentGateway');
const { createCheckoutService } = require('./services/checkoutService');
const { createFinancialReportService } = require('./services/financialReportService');
const { createCheckoutController } = require('./controllers/checkoutController');
const { createReportController } = require('./controllers/reportController');
const { createUserController } = require('./controllers/userController');
const checkoutRoutes = require('./views/checkoutRoutes');
const reportRoutes = require('./views/reportRoutes');
const userRoutes = require('./views/userRoutes');
const { createErrorHandler } = require('./middlewares/errorHandler');
const { createCache } = require('./utils/cache');

/**
 * Composition root: the only place where concrete dependencies are chosen and wired.
 * config → models → services → controllers → views (routes) → error middleware.
 */
function createApp({ config, db, logger }) {
  const models = createModels(db);
  const cache = createCache({ logger });
  const paymentGateway = createPaymentGateway({ apiKey: config.paymentGatewayKey, logger });

  const checkoutService = createCheckoutService({ db, models, paymentGateway, passwordHasher, cache });
  const financialReportService = createFinancialReportService({ models });

  const app = express();
  app.use(express.json());
  app.use(checkoutRoutes(createCheckoutController({ checkoutService })));
  app.use(reportRoutes(createReportController({ financialReportService })));
  app.use(userRoutes(createUserController({ models })));
  app.use(createErrorHandler({ logger }));
  return app;
}

module.exports = { createApp };

// Keeps the legacy `node src/app.js` command working.
if (require.main === module) require('./server');
