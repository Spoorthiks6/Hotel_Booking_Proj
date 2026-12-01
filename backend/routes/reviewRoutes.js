const express = require('express');
const { createReview, hotelReviews } = require('../controllers/reviewController');
const { protect } = require('../middleware/auth');

const router = express.Router();

router.post('/', protect, createReview);
router.get('/hotel/:hotelId', hotelReviews);

module.exports = router;
