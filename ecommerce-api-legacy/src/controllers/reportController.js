function createReportController({ financialReportService }) {
  return {
    async financialReport(req, res) {
      res.json(await financialReportService.generate());
    },
  };
}

module.exports = { createReportController };
