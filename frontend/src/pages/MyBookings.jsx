import { useEffect, useState } from 'react';
import api from '../api/axios';
import ConfirmModal from '../components/ConfirmModal';

function formatDate(value) {
  return new Date(value).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

export default function MyBookings() {
  const [bookings, setBookings] = useState([]);
  const [error, setError] = useState('');
  const [reviewDrafts, setReviewDrafts] = useState({});
  const [confirm, setConfirm] = useState(null);

  async function load() {
    try {
      const { data } = await api.get('/bookings/me');
      setBookings(data);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load bookings');
    }
  }

  useEffect(() => { load(); }, []);

  function cancel(booking) { setConfirm(booking); }

  async function confirmCancel() {
    const booking = confirm;
    setConfirm(null);
    if (!booking) return;
    setError('');
    try {
      await api.put(`/bookings/${booking._id}/cancel`);
      await load();
    } catch (err) {
      setError(err.response?.data?.message || 'Cancellation failed');
    }
  }

  function updateDraft(bookingId, field, value) {
    setReviewDrafts((prev) => ({ ...prev, [bookingId]: { ...prev[bookingId], [field]: value } }));
  }

  async function submitReview(bookingId) {
    setError('');
    const draft = reviewDrafts[bookingId] || {};
    try {
      await api.post('/reviews', { bookingId, rating: Number(draft.rating || 5), comment: draft.comment || '' });
      setReviewDrafts((prev) => ({ ...prev, [bookingId]: { ...draft, submitted: true } }));
    } catch (err) {
      setError(err.response?.data?.message || 'Review failed');
    }
  }

  return (
    <div className="my-bookings-page">
      <div className="page-heading">
        <div><span className="eyebrow">Your reservations</span><h2>My Bookings</h2><p>View your stays, manage reservations and share your experience.</p></div>
      </div>
      {error && <p className="error">{error}</p>}
      {bookings.length === 0 && <div className="empty-state-card"><strong>No bookings yet</strong><span>Your confirmed stays will appear here.</span></div>}
      <div className="booking-list">
        {bookings.map((b) => {
          const draft = reviewDrafts[b._id] || {};
          const selectedRating = Number(draft.rating || 5);
          return (
            <article key={b._id} className="customer-booking-card">
              <div className="booking-card-top">
                <div>
                  <span className="eyebrow">Reservation</span>
                  <h3>{b.hotel?.name || 'Hotel'} <span>· Room {b.room?.roomNumber}</span></h3>
                  <p className="muted">{b.room?.type ? `${b.room.type[0].toUpperCase()}${b.room.type.slice(1)} room` : 'Room'}</p>
                </div>
                <span className={b.status === 'confirmed' ? 'status-confirmed' : 'status-cancelled'}>{b.status}</span>
              </div>

              <div className="booking-stay-strip">
                <div><span>CHECK-IN</span><strong>{formatDate(b.checkIn)}</strong></div>
                <div className="stay-separator">→</div>
                <div><span>CHECK-OUT</span><strong>{formatDate(b.checkOut)}</strong></div>
                <div className="booking-nights"><span>DURATION</span><strong>{b.nights} night{b.nights === 1 ? '' : 's'}</strong></div>
                <div className="booking-total"><span>TOTAL</span><strong>₹{b.totalPrice}</strong></div>
              </div>

              {b.status === 'confirmed' && (
                <button className="btn danger booking-cancel-btn" onClick={() => cancel(b)}>Cancel booking</button>
              )}

              {b.status !== 'cancelled' && !draft.submitted && (
                <div className="review-panel">
                  <div><span className="eyebrow">Your experience</span><h4>Rate your stay</h4></div>
                  <div className="star-rating" aria-label={`Selected ${selectedRating} out of 5 stars`}>
                    {[1, 2, 3, 4, 5].map((star) => (
                      <button key={star} type="button" className={star <= selectedRating ? 'star-button selected' : 'star-button'} onClick={() => updateDraft(b._id, 'rating', star)} aria-label={`${star} star${star > 1 ? 's' : ''}`}>★</button>
                    ))}
                    <span className="rating-caption">{selectedRating}/5</span>
                  </div>
                  <textarea placeholder="Tell us about your stay (optional)" value={draft.comment || ''} onChange={(e) => updateDraft(b._id, 'comment', e.target.value)} rows="3" />
                  <button className="btn" onClick={() => submitReview(b._id)}>Submit review</button>
                </div>
              )}
              {draft.submitted && <div className="review-thanks">★ Thanks for sharing your experience!</div>}
            </article>
          );
        })}
      </div>
      <ConfirmModal
        open={!!confirm}
        title="Cancel this booking?"
        message={confirm ? `Your reservation at ${confirm.hotel?.name || 'the hotel'} will be cancelled and the room dates will be released. This action cannot be undone.` : ''}
        confirmText="Yes, cancel booking"
        danger
        onConfirm={confirmCancel}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}
