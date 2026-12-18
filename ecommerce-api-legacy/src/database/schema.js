const { PAYMENT_STATUS } = require('../models/paymentModel');

const SCHEMA = `
  PRAGMA foreign_keys = ON;
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT,
    email TEXT,
    pass TEXT
  );
  CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY,
    title TEXT,
    price REAL,
    active INTEGER
  );
  CREATE TABLE IF NOT EXISTS enrollments (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE
  );
  CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    enrollment_id INTEGER REFERENCES enrollments(id) ON DELETE CASCADE,
    amount REAL,
    status TEXT
  );
  CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY,
    action TEXT,
    created_at DATETIME
  );
`;

async function createSchema(db) {
  await db.exec(SCHEMA);
}

async function seedIfEmpty(db, { hashPassword, seedUserPassword }) {
  const { total } = await db.get('SELECT COUNT(*) AS total FROM users');
  if (total > 0) return;

  const passwordHash = await hashPassword(seedUserPassword);
  await db.transaction(async (tx) => {
    await tx.run('INSERT INTO users (name, email, pass) VALUES (?, ?, ?)',
      ['Leonan', 'leonan@fullcycle.com.br', passwordHash]);
    await tx.run('INSERT INTO courses (title, price, active) VALUES (?, ?, 1), (?, ?, 1)',
      ['Clean Architecture', 997.0, 'Docker', 497.0]);
    await tx.run('INSERT INTO enrollments (user_id, course_id) VALUES (1, 1)');
    await tx.run('INSERT INTO payments (enrollment_id, amount, status) VALUES (1, ?, ?)',
      [997.0, PAYMENT_STATUS.PAID]);
  });
}

async function initDatabase(db, options) {
  await createSchema(db);
  await seedIfEmpty(db, options);
}

module.exports = { initDatabase };
