const { Router } = require('express');
const asyncHandler = require('../middlewares/asyncHandler');

module.exports = (controller) => Router()
  .delete('/api/users/:id', asyncHandler(controller.deleteUser));
