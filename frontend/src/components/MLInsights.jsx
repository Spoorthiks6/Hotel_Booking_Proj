import { useEffect, useState } from 'react';
import api from '../api/axios';

function localDateString(date = new Date()) {
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60 * 1000).toISOString().slice(0, 10);
}

export default function MLInsights({ hotelId, rooms }) {
  const [roomId, setRoomId] = useState('');
  const [checkIn, setCheckIn] = useState(localDateString());
  const [leadTimeDays, setLeadTimeDays] = useState(30);
  const [suggestion, setSuggestion] = useState(null);
  const [suggestionError, setSuggestionError] = useState('');
  const [loadingSuggestion, setLoadingSuggestion] = useState(false);
  const [segments, setSegments] = useState(null);
  const [segmentsError, setSegmentsError] = useState('');

  useEffect(() => {
    if (!rooms.some((room) => room._id === roomId)) {
      setRoomId(rooms[0]?._id || '');
    }
  }, [rooms, roomId]);

  useEffect(() => {
    let active = true;
    api.get(`/ml/hotels/${hotelId}/guest-segments`)
      .then(({ data }) => { if (active) setSegments(data); })
      .catch((error) => {
        if (active) setSegmentsError(error.response?.data?.detail || 'Guest segments are unavailable.');
      });
    return () => { active = false; };
  }, [hotelId]);

  async function requestSuggestion(event) {
    event.preventDefault();
    setSuggestionError('');
    setSuggestion(null);
    setLoadingSuggestion(true);
    try {
      const { data } = await api.post(`/ml/hotels/${hotelId}/price-suggestion`, {
        roomId,
        checkIn,
        leadTimeDays: Number(leadTimeDays),
      });
      setSuggestion(data);
    } catch (error) {
      setSuggestionError(error.response?.data?.detail || 'Price suggestion is unavailable.');
    } finally {
      setLoadingSuggestion(false);
    }
  }

  return (
    <section className="staff-section-card">
      <div className="section-heading-row">
        <div>
          <span className="eyebrow">Machine learning</span>
          <h2>Pricing and Guest Insights</h2>
          <p className="muted">Suggestions support staff decisions; your existing pricing rules remain in effect.</p>
        </div>
      </div>
      <form className="staff-form-grid" onSubmit={requestSuggestion}>
        <label>
          Room
          <select value={roomId} onChange={(event) => setRoomId(event.target.value)} required>
            {rooms.map((room) => (
              <option key={room._id} value={room._id}>Room {room.roomNumber} · {room.type}</option>
            ))}
          </select>
        </label>
        <label>
          Check-in
          <input type="date" value={checkIn} onChange={(event) => setCheckIn(event.target.value)} required />
        </label>
        <label>
          Lead time (days)
          <input
            type="number"
            min="0"
            max="3650"
            value={leadTimeDays}
            onChange={(event) => setLeadTimeDays(event.target.value)}
            required
          />
        </label>
        <div className="full-width">
          <button className="btn" type="submit" disabled={!roomId || loadingSuggestion}>
            {loadingSuggestion ? 'Calculating…' : 'Get suggested nightly price'}
          </button>
        </div>
      </form>
      {suggestionError && <p className="error">{suggestionError}</p>}
      {suggestion && (
        <p className="ml-suggestion-result" role="status">
          Suggested nightly price: <strong>{suggestion.currency} {suggestion.suggestedPrice.toLocaleString()}</strong>
          {' · '}{suggestion.source === 'model' ? 'ML model' : 'Rule-based fallback'}
          {suggestion.source !== 'model' && ' (existing occupancy tiers used)'}
          <br />
          <small>Estimate assumes 2 adults, 1 night, and {suggestion.assumptions.leadTimeDays} days of lead time.</small>
        </p>
      )}

      <div className="section-heading-row ml-segment-heading">
        <div>
          <h3>Guest segments</h3>
          <p className="muted">Groups are based on booking patterns, not names or contact details.</p>
        </div>
      </div>
      {segmentsError && <p className="muted">{segmentsError}</p>}
      {segments && !segments.modelAvailable && (
        <p className="muted">Guest segmentation is unavailable until its model is trained.</p>
      )}
      {segments?.modelAvailable && segments.segments.length === 0 && (
        <p className="muted">No guest booking history is available for segmentation yet.</p>
      )}
      {segments?.segments?.length > 0 && (
        <div className="stats-grid">
          {segments.segments.map((segment) => (
            <div className="stat-card" key={segment.clusterId}>
              <span>{segment.name}</span>
              <strong>{segment.guestCount} guest(s)</strong>
              <small>
                Avg. {segment.meanBookingCount} bookings · {segment.meanNights} nights ·
                {' '}{segment.cancellationRate}% cancellation rate
              </small>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
