const sqlite3 = require('sqlite3');

function promisifyDriver(raw) {
  return {
    run: (sql, params = []) => new Promise((resolve, reject) => {
      raw.run(sql, params, function onRun(err) {
        if (err) return reject(err);
        return resolve({ lastID: this.lastID, changes: this.changes });
      });
    }),
    get: (sql, params = []) => new Promise((resolve, reject) => {
      raw.get(sql, params, (err, row) => (err ? reject(err) : resolve(row)));
    }),
    all: (sql, params = []) => new Promise((resolve, reject) => {
      raw.all(sql, params, (err, rows) => (err ? reject(err) : resolve(rows)));
    }),
    exec: (sql) => new Promise((resolve, reject) => {
      raw.exec(sql, (err) => (err ? reject(err) : resolve()));
    }),
  };
}

/**
 * Opens a SQLite connection with a promise API.
 * Every operation goes through a queue so that a transaction never interleaves
 * with statements issued by concurrent requests on the same connection.
 * Inside `transaction(work)`, `work` receives a handle that bypasses the queue.
 */
function createConnection(filename) {
  const raw = new sqlite3.Database(filename);
  const direct = promisifyDriver(raw);
  let queue = Promise.resolve();

  const enqueue = (task) => {
    const result = queue.then(task);
    queue = result.catch(() => {});
    return result;
  };

  const transaction = (work) => enqueue(async () => {
    await direct.exec('BEGIN');
    try {
      const result = await work(direct);
      await direct.exec('COMMIT');
      return result;
    } catch (err) {
      await direct.exec('ROLLBACK');
      throw err;
    }
  });

  return {
    run: (sql, params) => enqueue(() => direct.run(sql, params)),
    get: (sql, params) => enqueue(() => direct.get(sql, params)),
    all: (sql, params) => enqueue(() => direct.all(sql, params)),
    exec: (sql) => enqueue(() => direct.exec(sql)),
    transaction,
    close: () => enqueue(() => new Promise((resolve, reject) => {
      raw.close((err) => (err ? reject(err) : resolve()));
    })),
  };
}

module.exports = { createConnection };
