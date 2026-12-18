function createCourseModel(db) {
  return {
    findActiveById(id) {
      return db.get('SELECT id, title, price FROM courses WHERE id = ? AND active = 1', [id]);
    },

    /** One row per (course, enrollment); courses without enrollments yield one row with null enrollment. */
    listEnrollmentsWithPayments() {
      return db.all(`
        SELECT c.id      AS courseId,
               c.title   AS courseTitle,
               e.id      AS enrollmentId,
               u.name    AS studentName,
               p.amount  AS paymentAmount,
               p.status  AS paymentStatus
        FROM courses c
        LEFT JOIN enrollments e ON e.course_id = c.id
        LEFT JOIN users u       ON u.id = e.user_id
        LEFT JOIN payments p    ON p.enrollment_id = e.id
        ORDER BY c.id, e.id
      `);
    },
  };
}

module.exports = { createCourseModel };
