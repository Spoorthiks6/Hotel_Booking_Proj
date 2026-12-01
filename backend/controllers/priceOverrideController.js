const PriceOverride = require('../models/PriceOverride');
const Hotel = require('../models/Hotel');
const Room = require('../models/Room');
const { toUtcMidnight } = require('../utils/dateUtils');

async function assertOwnsHotel(hotelId, user) {
  const hotel = await Hotel.findById(hotelId);
  if (!hotel) throw { statusCode: 404, message: 'Hotel not found' };
  if (String(hotel.owner) !== String(user._id) && user.role !== 'admin') {
    throw { statusCode: 403, message: 'Not authorized for this hotel' };
  }
  return hotel;
}

// POST /api/price-overrides
async function createPriceOverride(req, res) {
  try {
    const { hotelId, roomId, startDate, endDate, adjustmentType, value, reason } = req.body;
    await assertOwnsHotel(hotelId, req.user);

    if (!startDate || !endDate || !adjustmentType || value == null) {
      return res.status(400).json({ message: 'hotelId, startDate, endDate, adjustmentType and value are required' });
    }

    const start = toUtcMidnight(startDate);
    const end = toUtcMidnight(endDate);
    const today = toUtcMidnight(new Date());

    if (start < today) return res.status(400).json({ message: 'Price override cannot start before today' });
    if (end < start) return res.status(400).json({ message: 'endDate must be on or after startDate' });
    if (!['percentage', 'fixed'].includes(adjustmentType)) {
      return res.status(400).json({ message: 'adjustmentType must be percentage or fixed' });
    }
    if (Number(value) < 0 || (adjustmentType === 'percentage' && Number(value) > 500)) {
      return res.status(400).json({ message: 'value must be a valid non-negative adjustment' });
    }

    if (roomId) {
      const room = await Room.findById(roomId);
      if (!room) return res.status(404).json({ message: 'Room not found' });
      if (String(room.hotel) !== String(hotelId)) {
        return res.status(403).json({ message: 'Room does not belong to this hotel' });
      }
    }

    const override = await PriceOverride.create({
      hotel: hotelId,
      room: roomId || null,
      startDate: start,
      endDate: end,
      adjustmentType,
      value: Number(value),
      reason: reason || '',
      createdBy: req.user._id,
    });

    res.status(201).json(override);
  } catch (err) {
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

// GET /api/price-overrides/hotel/:hotelId
async function listPriceOverrides(req, res) {
  try {
    await assertOwnsHotel(req.params.hotelId, req.user);
    const overrides = await PriceOverride.find({ hotel: req.params.hotelId })
      .populate('room', 'roomNumber type')
      .sort({ startDate: 1, createdAt: -1 });
    res.json(overrides);
  } catch (err) {
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

async function deletePriceOverride(req, res) {
  try {
    const override = await PriceOverride.findById(req.params.id);
    if (!override) return res.status(404).json({ message: 'Price override not found' });
    await assertOwnsHotel(override.hotel, req.user);
    await override.deleteOne();
    res.json({ message: 'Price override deleted' });
  } catch (err) {
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

module.exports = { createPriceOverride, listPriceOverrides, deletePriceOverride };
