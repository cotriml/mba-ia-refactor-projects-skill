const { Router } = require('express');
const asyncHandler = require('../middlewares/asyncHandler');

module.exports = (controller) => Router()
  .post('/api/checkout', asyncHandler(controller.checkout));
