const Review = require('../models/Review');
const Hotel = require('../models/Hotel');
const Booking = require('../models/Booking');

// POST /api/reviews  { bookingId, rating, comment }
async function createReview(req, res) {
  try {
    const { bookingId, rating, comment } = req.body;
    if (!bookingId || !rating) {
      return res.status(400).json({ message: 'bookingId and rating are required' });
    }
    const booking = await Booking.findById(bookingId);
    if (!booking) return res.status(404).json({ message: 'Booking not found' });
    if (String(booking.customer) !== String(req.user._id)) {
      return res.status(403).json({ message: 'You can only review your own bookings' });
    }
    if (booking.status === 'cancelled') {
      return res.status(400).json({ message: 'Cannot review a cancelled booking' });
    }

    const review = await Review.create({
      hotel: booking.hotel,
      customer: req.user._id,
      booking: booking._id,
      rating,
      comment,
    });

    // Recompute denormalized rating stats for the hotel
    const stats = await Review.aggregate([
      { $match: { hotel: booking.hotel } },
      { $group: { _id: '$hotel', avg: { $avg: '$rating' }, count: { $sum: 1 } } },
    ]);
    if (stats.length) {
      await Hotel.findByIdAndUpdate(booking.hotel, {
        avgRating: Math.round(stats[0].avg * 10) / 10,
        reviewCount: stats[0].count,
      });
    }

    res.status(201).json(review);
  } catch (err) {
    if (err.code === 11000) return res.status(409).json({ message: 'This booking has already been reviewed' });
    res.status(500).json({ message: err.message });
  }
}

// GET /api/reviews/hotel/:hotelId
async function hotelReviews(req, res) {
  try {
    const reviews = await Review.find({ hotel: req.params.hotelId })
      .populate('customer', 'name')
      .sort({ createdAt: -1 });
    res.json(reviews);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

module.exports = { createReview, hotelReviews };
