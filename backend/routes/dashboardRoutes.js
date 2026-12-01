const express = require('express');
const {
  revenueDashboard,
  occupancyDashboard,
  bookingTrends,
  cancellationAnalysis,
} = require('../controllers/dashboardController');
const { protect, authorize } = require('../middleware/auth');

const router = express.Router();

router.get('/:hotelId/revenue', protect, authorize('staff', 'admin'), revenueDashboard);
router.get('/:hotelId/occupancy', protect, authorize('staff', 'admin'), occupancyDashboard);
router.get('/:hotelId/booking-trends', protect, authorize('staff', 'admin'), bookingTrends);
router.get('/:hotelId/cancellations', protect, authorize('staff', 'admin'), cancellationAnalysis);

module.exports = router;
