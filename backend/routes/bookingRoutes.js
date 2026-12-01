const express = require('express');
const {
  createBooking,
  myBookings,
  cancelBooking,
  hotelBookings,
  hotelCalendar,
} = require('../controllers/bookingController');
const { protect, authorize } = require('../middleware/auth');

const router = express.Router();

router.post('/', protect, createBooking);
router.get('/me', protect, myBookings);
router.put('/:id/cancel', protect, cancelBooking);
router.get('/hotel/:hotelId', protect, authorize('staff', 'admin'), hotelBookings);
router.get('/hotel/:hotelId/calendar', protect, authorize('staff', 'admin'), hotelCalendar);

module.exports = router;
