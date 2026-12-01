const Room = require('../models/Room');
const RoomDateLock = require('../models/RoomDateLock');
const PriceOverride = require('../models/PriceOverride');
const { getNightsInRange } = require('./dateUtils');

// Dynamic pricing tiers based on occupancy % of the HOTEL for a given night:
//   occupancy < 40%        -> base price (x1.00)
//   40% <= occupancy < 70% -> +10%      (x1.10)
//   70% <= occupancy < 90% -> +25%      (x1.25)
//   occupancy >= 90%       -> +50%      (x1.50)
function priceMultiplierForOccupancy(occupancyPct) {
  if (occupancyPct >= 90) return 1.5;
  if (occupancyPct >= 70) return 1.25;
  if (occupancyPct >= 40) return 1.1;
  return 1.0;
}

// Occupancy for a hotel on one specific UTC-midnight night =
//   (booked, non-blocked rooms that night) / (total non-blocked rooms)
async function getOccupancyForNight(hotelId, night) {
  const totalRooms = await Room.countDocuments({ hotel: hotelId, isBlocked: false });
  if (totalRooms === 0) return { occupancyPct: 0, totalRooms: 0, bookedRooms: 0 };

  const roomIds = await Room.find({ hotel: hotelId, isBlocked: false }).distinct('_id');
  const bookedRooms = await RoomDateLock.countDocuments({
    room: { $in: roomIds },
    date: night,
  });

  const occupancyPct = (bookedRooms / totalRooms) * 100;
  return { occupancyPct, totalRooms, bookedRooms };
}

// Quotes the price for a single room across a date range, night by night,
// since occupancy (and therefore price) can differ from night to night.
async function quoteStay({ hotelId, roomId, basePrice, checkIn, checkOut }) {
  const nights = getNightsInRange(checkIn, checkOut);
  const breakdown = [];
  let totalPrice = 0;

  for (const night of nights) {
    const { occupancyPct } = await getOccupancyForNight(hotelId, night);
    const multiplier = priceMultiplierForOccupancy(occupancyPct);
    let nightlyPrice = basePrice * multiplier;

    // Manual staff pricing is layered on top of dynamic pricing.
    // A room-specific override wins over a hotel-wide override for the same night.
    const overrides = await PriceOverride.find({
      hotel: hotelId,
      $or: [{ room: roomId || null }, { room: null }],
      startDate: { $lte: night },
      endDate: { $gte: night },
    }).sort({ room: -1, createdAt: -1 }).lean();

    const override = overrides[0];
    if (override) {
      if (override.adjustmentType === 'percentage') {
        nightlyPrice *= 1 + Number(override.value) / 100;
      } else {
        nightlyPrice += Number(override.value);
      }
    }

    nightlyPrice = Math.round(Math.max(0, nightlyPrice) * 100) / 100;
    breakdown.push({
      date: night,
      occupancyPct: Math.round(occupancyPct),
      multiplier,
      manualOverride: override
        ? { type: override.adjustmentType, value: override.value, reason: override.reason }
        : null,
      price: nightlyPrice,
    });
    totalPrice += nightlyPrice;
  }

  const avgPricePerNight = nights.length
    ? Math.round((totalPrice / nights.length) * 100) / 100
    : basePrice;

  return {
    nights: nights.length,
    breakdown,
    pricePerNight: avgPricePerNight,
    totalPrice: Math.round(totalPrice * 100) / 100,
  };
}

module.exports = { priceMultiplierForOccupancy, getOccupancyForNight, quoteStay };
