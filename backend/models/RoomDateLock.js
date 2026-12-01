const mongoose = require('mongoose');

const roomDateLockSchema = new mongoose.Schema({
  room: { type: mongoose.Schema.Types.ObjectId, ref: 'Room', required: true },
  date: { type: Date, required: true }, // UTC midnight, one document per night
  booking: { type: mongoose.Schema.Types.ObjectId, ref: 'Booking', required: true },
});

// The core anti-double-booking guarantee.
roomDateLockSchema.index({ room: 1, date: 1 }, { unique: true });

module.exports = mongoose.model('RoomDateLock', roomDateLockSchema);