const Room = require('../models/Room');
const Hotel = require('../models/Hotel');

async function assertOwnsHotel(hotelId, user) {
  const hotel = await Hotel.findById(hotelId);
  if (!hotel) throw { statusCode: 404, message: 'Hotel not found' };
  if (String(hotel.owner) !== String(user._id) && user.role !== 'admin') {
    throw { statusCode: 403, message: 'Not authorized for this hotel' };
  }
  return hotel;
}

// POST /api/hotels/:hotelId/rooms  (staff/admin)
async function addRoom(req, res) {
  try {
    await assertOwnsHotel(req.params.hotelId, req.user);
    const { roomNumber, type, basePrice, capacity, images } = req.body;
    if (!roomNumber || basePrice == null) {
      return res.status(400).json({ message: 'roomNumber and basePrice are required' });
    }
    const room = await Room.create({
      hotel: req.params.hotelId,
      roomNumber,
      type,
      basePrice,
      capacity,
      images,
    });
    res.status(201).json(room);
  } catch (err) {
    if (err.code === 11000) return res.status(409).json({ message: 'Room number already exists in this hotel' });
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

// GET /api/hotels/:hotelId/rooms
async function listRooms(req, res) {
  try {
    const rooms = await Room.find({ hotel: req.params.hotelId }).sort({ roomNumber: 1 });
    res.json(rooms);
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// PUT /api/rooms/:id/price  (staff/admin) - "Change price"
async function changePrice(req, res) {
  try {
    const room = await Room.findById(req.params.id);
    if (!room) return res.status(404).json({ message: 'Room not found' });
    await assertOwnsHotel(room.hotel, req.user);
    const { basePrice } = req.body;
    if (basePrice == null || basePrice < 0) {
      return res.status(400).json({ message: 'Valid basePrice is required' });
    }
    room.basePrice = basePrice;
    await room.save();
    res.json(room);
  } catch (err) {
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

// PUT /api/rooms/:id/block  (staff/admin) - "Block room"
async function blockRoom(req, res) {
  try {
    const room = await Room.findById(req.params.id);
    if (!room) return res.status(404).json({ message: 'Room not found' });
    await assertOwnsHotel(room.hotel, req.user);
    const { isBlocked, blockReason } = req.body;
    room.isBlocked = !!isBlocked;
    room.blockReason = isBlocked ? (blockReason || 'Blocked by staff') : '';
    await room.save();
    res.json(room);
  } catch (err) {
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}


// PUT /api/rooms/:id (staff/admin) - edit room details/images
async function updateRoom(req, res) {
  try {
    const room = await Room.findById(req.params.id);
    if (!room) return res.status(404).json({ message: 'Room not found' });
    await assertOwnsHotel(room.hotel, req.user);
    const { roomNumber, type, capacity, images } = req.body;
    if (roomNumber != null && !String(roomNumber).trim()) {
      return res.status(400).json({ message: 'roomNumber cannot be empty' });
    }
    if (roomNumber != null) room.roomNumber = String(roomNumber).trim();
    if (type != null) room.type = type;
    if (capacity != null) room.capacity = Number(capacity);
    if (images != null) room.images = Array.isArray(images) ? images.filter(Boolean).map((x) => String(x).trim()) : [];
    await room.save();
    res.json(room);
  } catch (err) {
    if (err.code === 11000) return res.status(409).json({ message: 'Room number already exists in this hotel' });
    res.status(err.statusCode || 500).json({ message: err.message });
  }
}

module.exports = { addRoom, listRooms, changePrice, blockRoom, updateRoom, assertOwnsHotel };
