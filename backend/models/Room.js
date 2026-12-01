const mongoose = require('mongoose');

const roomSchema = new mongoose.Schema(
  {
    hotel: { type: mongoose.Schema.Types.ObjectId, ref: 'Hotel', required: true, index: true },
    roomNumber: { type: String, required: true },
    type: { type: String, enum: ['single', 'double', 'deluxe', 'suite'], default: 'double' },
    basePrice: { type: Number, required: true, min: 0 },
    capacity: { type: Number, default: 2 },
    // Staff can block a room entirely (maintenance etc.) regardless of dates
    isBlocked: { type: Boolean, default: false },
    blockReason: { type: String, default: '' },
    images: [{ type: String }],
  },
  { timestamps: true }
);

// A room number must be unique within a given hotel
roomSchema.index({ hotel: 1, roomNumber: 1 }, { unique: true });

module.exports = mongoose.model('Room', roomSchema);
