const mongoose = require('mongoose');
const Booking = require('../models/Booking');
const Room = require('../models/Room');
const RoomDateLock = require('../models/RoomDateLock');
const Hotel = require('../models/Hotel');
const { getOccupancyForNight } = require('../utils/pricing');
const { toUtcMidnight, getNightsInRange, addUtcDays } = require('../utils/dateUtils');

function parseRange(req) {
  const to = req.query.to ? toUtcMidnight(req.query.to) : toUtcMidnight(new Date());
  const from = req.query.from
    ? toUtcMidnight(req.query.from)
    : toUtcMidnight(new Date(to.getTime() - 29 * 24 * 60 * 60 * 1000));
  // Date pickers are inclusive. Queries use an exclusive upper bound so the
  // selected 'To' date includes the whole day instead of ending at 00:00.
  const toExclusive = addUtcDays(to, 1);
  return { from, to, toExclusive };
}

async function assertDashboardAccess(req, hotelId) {
  const hotel = await Hotel.findById(hotelId).select('owner');
  if (!hotel) throw { statusCode: 404, message: 'Hotel not found' };
  if (req.user.role === 'staff' && String(hotel.owner) !== String(req.user._id)) {
    throw { statusCode: 403, message: 'Not authorized for this hotel' };
  }
}


// GET /api/dashboard/:hotelId/revenue?from=&to=
// Revenue is attributed to the nights actually stayed, not the date the
// booking was created. This makes future reservations appear in the revenue
// dashboard only when their stay dates fall inside the selected range.
async function revenueDashboard(req, res) {
  try {
    await assertDashboardAccess(req, req.params.hotelId);
    const hotelId = new mongoose.Types.ObjectId(req.params.hotelId);
    const { from, to, toExclusive } = parseRange(req);

    const bookings = await Booking.find({
      hotel: hotelId,
      status: { $ne: 'cancelled' },
      checkIn: { $lt: toExclusive },
      checkOut: { $gt: from },
    })
      .populate('room', 'type')
      .lean();

    const revenueByDay = new Map();
    const revenueByRoomType = new Map();
    let totalRevenue = 0;
    const contributingBookings = new Set();

    for (const booking of bookings) {
      const nights = getNightsInRange(booking.checkIn, booking.checkOut);
      if (!nights.length) continue;
      const fallbackNightly = Number(booking.totalPrice || 0) / nights.length;
      let bookingContributed = false;

      nights.forEach((night, index) => {
        if (night < from || night >= toExclusive) return;
        const amount = Number(booking.nightlyPrices?.[index] ?? fallbackNightly);
        const key = night.toISOString().slice(0, 10);
        revenueByDay.set(key, (revenueByDay.get(key) || 0) + amount);
        const roomType = booking.room?.type || 'Unknown';
        revenueByRoomType.set(roomType, (revenueByRoomType.get(roomType) || 0) + amount);
        totalRevenue += amount;
        bookingContributed = true;
      });

      if (bookingContributed) contributingBookings.add(String(booking._id));
    }

    const revenueByDayResult = [...revenueByDay.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([_id, revenue]) => ({ _id, revenue: Math.round(revenue * 100) / 100 }));

    const revenueByRoomTypeResult = [...revenueByRoomType.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([_id, revenue]) => ({ _id, revenue: Math.round(revenue * 100) / 100 }));

    const bookingCount = contributingBookings.size;
    const roundedRevenue = Math.round(totalRevenue * 100) / 100;

    res.json({
      range: { from, to },
      totals: {
        totalRevenue: roundedRevenue,
        totalBookings: bookingCount,
        avgBookingValue: bookingCount ? Math.round((roundedRevenue / bookingCount) * 100) / 100 : 0,
      },
      revenueByDay: revenueByDayResult,
      revenueByRoomType: revenueByRoomTypeResult,
      revenueBasis: 'stay_dates',
    });
  } catch (err) {
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

// GET /api/dashboard/:hotelId/occupancy?from=&to=
async function occupancyDashboard(req, res) {
  try {
    await assertDashboardAccess(req, req.params.hotelId);
    const hotelId = req.params.hotelId;
    const { from, to } = parseRange(req);
    const nights = getNightsInRange(from, new Date(to.getTime() + 24 * 60 * 60 * 1000));

    const daily = [];
    for (const night of nights) {
      const { occupancyPct, totalRooms, bookedRooms } = await getOccupancyForNight(hotelId, night);
      daily.push({
        date: night,
        occupancyPct: Math.round(occupancyPct * 10) / 10,
        totalRooms,
        bookedRooms,
      });
    }

    const avgOccupancy = daily.length
      ? Math.round((daily.reduce((s, d) => s + d.occupancyPct, 0) / daily.length) * 10) / 10
      : 0;

    res.json({ range: { from, to }, avgOccupancy, daily });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// GET /api/dashboard/:hotelId/booking-trends?from=&to=
async function bookingTrends(req, res) {
  try {
    await assertDashboardAccess(req, req.params.hotelId);
    const hotelId = new mongoose.Types.ObjectId(req.params.hotelId);
    const { from, to, toExclusive } = parseRange(req);

    const trends = await Booking.aggregate([
      { $match: { hotel: hotelId, createdAt: { $gte: from, $lt: toExclusive } } },
      {
        $group: {
          _id: { $dateToString: { format: '%Y-%m-%d', date: '$createdAt' } },
          totalBookings: { $sum: 1 },
          confirmed: { $sum: { $cond: [{ $eq: ['$status', 'confirmed'] }, 1, 0] } },
          cancelled: { $sum: { $cond: [{ $eq: ['$status', 'cancelled'] }, 1, 0] } },
          avgNights: { $avg: '$nights' },
        },
      },
      { $sort: { _id: 1 } },
    ]);

    const byLeadTime = await Booking.aggregate([
      { $match: { hotel: hotelId, createdAt: { $gte: from, $lt: toExclusive } } },
      {
        $project: {
          leadDays: { $divide: [{ $subtract: ['$checkIn', '$createdAt'] }, 1000 * 60 * 60 * 24] },
        },
      },
      {
        $bucket: {
          groupBy: '$leadDays',
          boundaries: [-1, 1, 3, 7, 14, 30, 90, 100000],
          default: 'other',
          output: { count: { $sum: 1 } },
        },
      },
    ]);

    res.json({ range: { from, to }, trends, bookingLeadTimeBuckets: byLeadTime });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// GET /api/dashboard/:hotelId/cancellations?from=&to=
async function cancellationAnalysis(req, res) {
  try {
    await assertDashboardAccess(req, req.params.hotelId);
    const hotelId = new mongoose.Types.ObjectId(req.params.hotelId);
    const { from, to, toExclusive } = parseRange(req);

    const overall = await Booking.aggregate([
      { $match: { hotel: hotelId, createdAt: { $gte: from, $lt: toExclusive } } },
      {
        $group: {
          _id: null,
          total: { $sum: 1 },
          cancelled: { $sum: { $cond: [{ $eq: ['$status', 'cancelled'] }, 1, 0] } },
          lostRevenue: {
            $sum: { $cond: [{ $eq: ['$status', 'cancelled'] }, '$totalPrice', 0] },
          },
        },
      },
    ]);

    const byDay = await Booking.aggregate([
      { $match: { hotel: hotelId, status: 'cancelled', cancelledAt: { $gte: from, $lt: toExclusive } } },
      {
        $group: {
          _id: { $dateToString: { format: '%Y-%m-%d', date: '$cancelledAt' } },
          cancellations: { $sum: 1 },
        },
      },
      { $sort: { _id: 1 } },
    ]);

    // How far in advance of check-in cancellations tend to happen
    const leadTimeAtCancellation = await Booking.aggregate([
      { $match: { hotel: hotelId, status: 'cancelled', cancelledAt: { $gte: from, $lt: toExclusive } } },
      {
        $project: {
          daysBeforeCheckIn: {
            $divide: [{ $subtract: ['$checkIn', '$cancelledAt'] }, 1000 * 60 * 60 * 24],
          },
        },
      },
      {
        $bucket: {
          groupBy: '$daysBeforeCheckIn',
          boundaries: [-100000, 0, 1, 3, 7, 14, 100000],
          default: 'other',
          output: { count: { $sum: 1 } },
        },
      },
    ]);

    const summary = overall[0] || { total: 0, cancelled: 0, lostRevenue: 0 };
    const cancellationRate = summary.total ? Math.round((summary.cancelled / summary.total) * 1000) / 10 : 0;

    res.json({
      range: { from, to },
      totalBookings: summary.total,
      totalCancellations: summary.cancelled,
      cancellationRate,
      lostRevenue: summary.lostRevenue,
      cancellationsByDay: byDay,
      leadTimeAtCancellation,
    });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

module.exports = { revenueDashboard, occupancyDashboard, bookingTrends, cancellationAnalysis };
