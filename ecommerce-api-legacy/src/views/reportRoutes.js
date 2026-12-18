const { Router } = require('express');
const asyncHandler = require('../middlewares/asyncHandler');

module.exports = (controller) => Router()
  .get('/api/admin/financial-report', asyncHandler(controller.financialReport));
