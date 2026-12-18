const { parsePositiveInt } = require('../utils/validators');

function createUserController({ models }) {
  return {
    async deleteUser(req, res) {
      const userId = parsePositiveInt(req.params.id);
      await models.users.deleteById(userId);
      res.send('Usuário deletado');
    },
  };
}

module.exports = { createUserController };
