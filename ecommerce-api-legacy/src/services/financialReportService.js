const { PAYMENT_STATUS } = require('../models/paymentModel');

const UNKNOWN_STUDENT = 'Unknown';

/** Folds the joined rows into [{ course, revenue, students: [{ student, paid }] }]. */
function buildReport(rows) {
  const byCourse = new Map();
  for (const row of rows) {
    if (!byCourse.has(row.courseId)) {
      byCourse.set(row.courseId, { course: row.courseTitle, revenue: 0, students: [] });
    }
    if (row.enrollmentId === null) continue;

    const entry = byCourse.get(row.courseId);
    if (row.paymentStatus === PAYMENT_STATUS.PAID) entry.revenue += row.paymentAmount;
    entry.students.push({
      student: row.studentName ?? UNKNOWN_STUDENT,
      paid: row.paymentAmount ?? 0,
    });
  }
  return [...byCourse.values()];
}

function createFinancialReportService({ models }) {
  return {
    async generate() {
      const rows = await models.courses.listEnrollmentsWithPayments();
      return buildReport(rows);
    },
  };
}

module.exports = { createFinancialReportService, buildReport };
