const mongoose = require('mongoose');

const priceOverrideSchema = new mongoose.Schema(
  {
    hotel: { type: mongoose.Schema.Types.ObjectId, ref: 'Hotel', required: true, index: true },
    room: { type: mongoose.Schema.Types.ObjectId, ref: 'Room', default: null, index: true }, // null = all rooms
    startDate: { type: Date, required: true },
    endDate: { type: Date, required: true }, // inclusive
    adjustmentType: { type: String, enum: ['percentage', 'fixed'], required: true },
    value: { type: Number, required: true },
    reason: { type: String, default: '' },
    createdBy: { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true },
  },
  { timestamps: true }
);

priceOverrideSchema.index({ hotel: 1, room: 1, startDate: 1, endDate: 1 });

module.exports = mongoose.model('PriceOverride', priceOverrideSchema);
