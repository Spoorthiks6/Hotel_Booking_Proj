const mongoose = require('mongoose');
const Room = require('../models/Room');
const Hotel = require('../models/Hotel');
const Booking = require('../models/Booking');
const RoomDateLock = require('../models/RoomDateLock');
const { getNightsInRange, diffNights, isPastDate } = require('../utils/dateUtils');
const { quoteStay } = require('../utils/pricing');

// POST /api/bookings
async function createBooking(req, res) {
  try {
    const { roomId, checkIn, checkOut } = req.body;
    if (!roomId || !checkIn || !checkOut) {
      return res.status(400).json({ message: 'roomId, checkIn and checkOut are required' });
    }

    if (isPastDate(checkIn) || isPastDate(checkOut)) {
      return res.status(400).json({ message: 'Booking dates cannot be before today' });
    }

    const nights = diffNights(checkIn, checkOut);
    if (nights <= 0) {
      return res.status(400).json({ message: 'checkOut must be after checkIn' });
    }

    const room = await Room.findById(roomId);
    if (!room) return res.status(404).json({ message: 'Room not found' });
    if (room.isBlocked) return res.status(409).json({ message: 'Room is currently blocked and not bookable' });

    const hotel = await Hotel.findById(room.hotel);

    // Compute dynamic price prior to locking/booking
    const quote = await quoteStay({ hotelId: room.hotel, roomId: room._id, basePrice: room.basePrice, checkIn, checkOut });

    const bookingId = new mongoose.Types.ObjectId();
    const nightDates = getNightsInRange(checkIn, checkOut);
    const lockDocs = nightDates.map((date) => ({ room: room._id, date, booking: bookingId }));

    try {
      // Attempt ordered insertion of date locks. 
      // If any night is already taken, Mongo's unique index triggers error 11000.
      await RoomDateLock.insertMany(lockDocs, { ordered: true });
    } catch (err) {
      // Roll back any locks that succeeded before the duplicate-key failure
      await RoomDateLock.deleteMany({ booking: bookingId });
      if (err.code === 11000) {
        return res.status(409).json({
          message: 'Room is not available for the selected dates (overlaps an existing booking)',
        });
      }
      throw err;
    }

    const booking = await Booking.create({
      _id: bookingId,
      room: room._id,
      hotel: room.hotel,
      customer: req.user._id,
      checkIn: nightDates[0],
      checkOut: new Date(nightDates[nightDates.length - 1].getTime() + 24 * 60 * 60 * 1000),
      nights,
      basePrice: room.basePrice,
      pricePerNight: quote.pricePerNight,
      nightlyPrices: quote.breakdown.map((night) => night.price),
      totalPrice: quote.totalPrice,
      status: 'confirmed',
    });

    res.status(201).json({ booking, hotel: hotel ? hotel.name : undefined, priceBreakdown: quote.breakdown });
  } catch (err) {
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

// GET /api/bookings/me
async function myBookings(req, res) {
  try {
    const bookings = await Booking.find({ customer: req.user._id })
      .populate('room', 'roomNumber type')
      .populate('hotel', 'name location')
      .sort({ createdAt: -1 });
    res.json(bookings);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// PUT /api/bookings/:id/cancel
async function cancelBooking(req, res) {
  try {
    const booking = await Booking.findById(req.params.id);
    if (!booking) return res.status(404).json({ message: 'Booking not found' });

    const isOwner = String(booking.customer) === String(req.user._id);
    const isAdmin = req.user.role === 'admin';
    const isStaffOwner = req.user.role === 'staff' && String(booking.hotel) === String(req.user.hotel);
    if (!isOwner && !isAdmin && !isStaffOwner) {
      return res.status(403).json({ message: 'Not authorized to cancel this booking' });
    }
    if (booking.status === 'cancelled') {
      return res.status(400).json({ message: 'Booking is already cancelled' });
    }

    booking.status = 'cancelled';
    booking.cancelledAt = new Date();
    await booking.save();

    // Release the locked nights so the room becomes bookable again
    await RoomDateLock.deleteMany({ booking: booking._id });

    res.json(booking);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// GET /api/bookings/hotel/:hotelId  (staff/admin) - "Manage bookings"
async function hotelBookings(req, res) {
  try {
    const { status } = req.query;
    if (req.user.role === 'staff' && String(req.user.hotel) !== String(req.params.hotelId)) {
      return res.status(403).json({ message: 'Not authorized for this hotel' });
    }
    const filter = { hotel: req.params.hotelId };
    if (status) filter.status = status;
    const bookings = await Booking.find(filter)
      .populate('room', 'roomNumber type')
      .populate('customer', 'name email')
      .sort({ createdAt: -1 });
    res.json(bookings);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}


async function hotelCalendar(req, res) {
  try {
    const { from, to } = req.query;
    if (!from || !to) return res.status(400).json({ message: 'from and to are required' });
    if (req.user.role === 'staff' && String(req.user.hotel) !== String(req.params.hotelId)) {
      return res.status(403).json({ message: 'Not authorized for this hotel' });
    }

    const start = new Date(from);
    const end = new Date(to);
    if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime()) || start > end) {
      return res.status(400).json({ message: 'Invalid calendar date range' });
    }

    const rooms = await Room.find({ hotel: req.params.hotelId }).sort({ roomNumber: 1 }).lean();
    const locks = await RoomDateLock.find({
      room: { $in: rooms.map((r) => r._id) },
      date: { $gte: start, $lte: end },
    }).populate('booking', 'customer status checkIn checkOut totalPrice').lean();

    const lockMap = new Map();
    for (const lock of locks) {
      lockMap.set(`${String(lock.room)}_${lock.date.toISOString().slice(0, 10)}`, {
        bookingId: lock.booking?._id,
        status: lock.booking?.status,
        customer: lock.booking?.customer,
      });
    }

    const dates = [];
    const cursor = new Date(start);
    while (cursor <= end) {
      dates.push(cursor.toISOString().slice(0, 10));
      cursor.setUTCDate(cursor.getUTCDate() + 1);
    }

    const calendar = rooms.map((room) => ({
      room: {
        _id: room._id,
        roomNumber: room.roomNumber,
        type: room.type,
        isBlocked: room.isBlocked,
        blockReason: room.blockReason,
      },
      dates: dates.map((date) => ({
        date,
        booking: lockMap.get(`${String(room._id)}_${date}`) || null,
      })),
    }));

    res.json({ dates, calendar });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

module.exports = { createBooking, myBookings, cancelBooking, hotelBookings, hotelCalendar };
