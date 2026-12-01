// All dates are normalized to UTC midnight so that day-based comparisons
// (occupancy, overlap, per-night locks) are simple and unambiguous.

function toUtcMidnight(dateInput) {
  const d = new Date(dateInput);
  return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()));
}

// Returns an array of UTC-midnight Date objects for each night of the stay.
// checkOut is EXCLUSIVE (the guest leaves that morning), so a stay from
// 01 Oct -> 05 Oct occupies the nights of 01, 02, 03, 04 Oct (4 nights).
function getNightsInRange(checkIn, checkOut) {
  const start = toUtcMidnight(checkIn);
  const end = toUtcMidnight(checkOut);
  const nights = [];
  const cursor = new Date(start);
  while (cursor < end) {
    nights.push(new Date(cursor));
    cursor.setUTCDate(cursor.getUTCDate() + 1);
  }
  return nights;
}

function diffNights(checkIn, checkOut) {
  const start = toUtcMidnight(checkIn);
  const end = toUtcMidnight(checkOut);
  return Math.round((end - start) / (1000 * 60 * 60 * 24));
}

function isPastDate(dateInput) {
  return toUtcMidnight(dateInput) < toUtcMidnight(new Date());
}

function addUtcDays(dateInput, days) {
  const d = toUtcMidnight(dateInput);
  d.setUTCDate(d.getUTCDate() + days);
  return d;
}

module.exports = { toUtcMidnight, getNightsInRange, diffNights, isPastDate, addUtcDays };
