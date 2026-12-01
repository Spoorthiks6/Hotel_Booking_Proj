const Hotel = require('../models/Hotel');
const Room = require('../models/Room');
const RoomDateLock = require('../models/RoomDateLock');
const { getNightsInRange, diffNights, isPastDate } = require('../utils/dateUtils');
const { quoteStay } = require('../utils/pricing');

// POST /api/hotels  (staff/admin)
async function createHotel(req, res) {
  try {
    const { name, description, location, amenities, images } = req.body;
    if (!name || !location || !location.city || !location.country) {
      return res.status(400).json({ message: 'name and location.city/location.country are required' });
    }
    const hotel = await Hotel.create({
      name,
      description,
      location,
      amenities,
      images,
      owner: req.user._id,
    });
    // Link the creating staff user to this hotel if they don't have one yet
    if (req.user.role === 'staff' && !req.user.hotel) {
      req.user.hotel = hotel._id;
      await req.user.save();
    }
    res.status(201).json(hotel);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// GET /api/hotels
// Query params: city, minPrice, maxPrice, checkIn, checkOut, page, limit
async function searchHotels(req, res) {
  try {
    const { city, minPrice, maxPrice, checkIn, checkOut, page = 1, limit = 10 } = req.query;

    if ((checkIn && isPastDate(checkIn)) || (checkOut && isPastDate(checkOut))) {
      return res.status(400).json({ message: 'Dates cannot be before today' });
    }
    if (checkIn && checkOut && diffNights(checkIn, checkOut) <= 0) {
      return res.status(400).json({ message: 'checkOut must be after checkIn' });
    }

    const hotelFilter = {};
    if (city) hotelFilter['location.city'] = { $regex: city, $options: 'i' };

    let hotels = await Hotel.find(hotelFilter).sort({ createdAt: -1 }).lean();

    // Attach room-price range + availability info per hotel
    const results = [];
    for (const hotel of hotels) {
      const rooms = await Room.find({ hotel: hotel._id, isBlocked: false }).lean();
      if (rooms.length === 0) continue;

      let availableRooms = rooms;
      if (checkIn && checkOut) {
        availableRooms = await filterAvailableRooms(rooms, checkIn, checkOut);
      }

      const prices = rooms.map((r) => r.basePrice);
      const minRoomPrice = Math.min(...prices);
      const maxRoomPrice = Math.max(...prices);

      if (minPrice && maxRoomPrice < Number(minPrice)) continue;
      if (maxPrice && minRoomPrice > Number(maxPrice)) continue;
      if ((checkIn && checkOut) && availableRooms.length === 0) continue;

      results.push({
        ...hotel,
        priceRange: { min: minRoomPrice, max: maxRoomPrice },
        totalRooms: rooms.length,
        availableRooms: availableRooms.length,
      });
    }

    const start = (Number(page) - 1) * Number(limit);
    const paged = results.slice(start, start + Number(limit));

    res.json({ total: results.length, page: Number(page), limit: Number(limit), hotels: paged });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// Helper: given a list of room docs, return only those with NO locked night
// in [checkIn, checkOut).
async function filterAvailableRooms(rooms, checkIn, checkOut) {
  const nights = getNightsInRange(checkIn, checkOut);
  const roomIds = rooms.map((r) => r._id);
  const locks = await RoomDateLock.find({ room: { $in: roomIds }, date: { $in: nights } }).lean();
  const lockedRoomIds = new Set(locks.map((l) => String(l.room)));
  return rooms.filter((r) => !lockedRoomIds.has(String(r._id)));
}

// GET /api/hotels/:id
async function getHotel(req, res) {
  try {
    const hotel = await Hotel.findById(req.params.id).lean();
    if (!hotel) return res.status(404).json({ message: 'Hotel not found' });

    const rooms = await Room.find({ hotel: hotel._id }).lean();
    const { checkIn, checkOut } = req.query;

    let roomsWithAvailability = rooms;
    if (checkIn && checkOut) {
      if (isPastDate(checkIn) || isPastDate(checkOut)) {
        return res.status(400).json({ message: 'Dates cannot be before today' });
      }

      const nights = diffNights(checkIn, checkOut);
      if (nights <= 0) return res.status(400).json({ message: 'checkOut must be after checkIn' });

      roomsWithAvailability = await Promise.all(
        rooms.map(async (room) => {
          const available = !room.isBlocked && (await filterAvailableRooms([room], checkIn, checkOut)).length === 1;
          let quote = null;
          if (available) {
            quote = await quoteStay({ hotelId: hotel._id, roomId: room._id, basePrice: room.basePrice, checkIn, checkOut });
          }
          return { ...room, available, quote };
        })
      );
    }

    res.json({ hotel, rooms: roomsWithAvailability });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// GET /api/hotels/:id/availability
async function checkAvailability(req, res) {
  try {
    const hotelId = req.params.id;
    const { checkIn, checkOut } = req.query;

    if (!checkIn || !checkOut) {
      return res.status(400).json({ message: 'checkIn and checkOut query parameters are required' });
    }

    if (isPastDate(checkIn) || isPastDate(checkOut)) {
      return res.status(400).json({ message: 'Dates cannot be before today' });
    }

    const nights = diffNights(checkIn, checkOut);
    if (nights <= 0) {
      return res.status(400).json({ message: 'checkOut must be after checkIn' });
    }

    const rooms = await Room.find({ hotel: hotelId }).lean();
    const pricing = {};
    const availability = {};

    for (const room of rooms) {
      const isAvailable = !room.isBlocked && (await filterAvailableRooms([room], checkIn, checkOut)).length === 1;
      availability[room._id] = isAvailable;

      if (isAvailable) {
        const quote = await quoteStay({ hotelId, roomId: room._id, basePrice: room.basePrice, checkIn, checkOut });
        pricing[room._id] = quote.totalPrice || quote; 
      } else {
        pricing[room._id] = room.basePrice * nights;
      }
    }

    res.json({ pricing, availability });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// PUT /api/hotels/:id  (staff/admin - owner only)
async function updateHotel(req, res) {
  try {
    const hotel = await Hotel.findById(req.params.id);
    if (!hotel) return res.status(404).json({ message: 'Hotel not found' });
    if (String(hotel.owner) !== String(req.user._id) && req.user.role !== 'admin') {
      return res.status(403).json({ message: 'Not authorized to edit this hotel' });
    }
    Object.assign(hotel, req.body);
    await hotel.save();
    res.json(hotel);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

module.exports = { 
  createHotel, 
  searchHotels, 
  getHotel, 
  updateHotel, 
  filterAvailableRooms, 
  checkAvailability 
};