const express = require('express');
const { createHotel, searchHotels, getHotel, updateHotel, checkAvailability } = require('../controllers/hotelController');
const { addRoom, listRooms } = require('../controllers/roomController');
const { protect, authorize } = require('../middleware/auth');

const router = express.Router();

router.get('/', searchHotels);
router.get('/:id/availability', checkAvailability); // <-- Added availability route here
router.get('/:id', getHotel);
router.post('/', protect, authorize('staff', 'admin'), createHotel);
router.put('/:id', protect, authorize('staff', 'admin'), updateHotel);

router.get('/:hotelId/rooms', listRooms);
router.post('/:hotelId/rooms', protect, authorize('staff', 'admin'), addRoom);

module.exports = router;