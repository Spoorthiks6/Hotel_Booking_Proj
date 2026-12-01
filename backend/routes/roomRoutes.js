const express = require('express');
const { changePrice, blockRoom, updateRoom } = require('../controllers/roomController');
const { protect, authorize } = require('../middleware/auth');

const router = express.Router();

router.put('/:id', protect, authorize('staff', 'admin'), updateRoom);
router.put('/:id/price', protect, authorize('staff', 'admin'), changePrice);
router.put('/:id/block', protect, authorize('staff', 'admin'), blockRoom);

module.exports = router;
