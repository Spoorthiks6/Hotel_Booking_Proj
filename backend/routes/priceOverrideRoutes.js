const express = require('express');
const {
  createPriceOverride,
  listPriceOverrides,
  deletePriceOverride,
} = require('../controllers/priceOverrideController');
const { protect, authorize } = require('../middleware/auth');

const router = express.Router();

router.use(protect, authorize('staff', 'admin'));
router.post('/', createPriceOverride);
router.get('/hotel/:hotelId', listPriceOverrides);
router.delete('/:id', deletePriceOverride);

module.exports = router;
