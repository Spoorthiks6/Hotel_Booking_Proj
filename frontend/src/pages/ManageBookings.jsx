import { useEffect, useState } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import ConfirmModal from '../components/ConfirmModal';

export default function ManageBookings() {
  const { user } = useAuth();
  const [hotel, setHotel] = useState(null);
  const [bookings, setBookings] = useState([]);
  const [cancellationRisks, setCancellationRisks] = useState({});
  const [riskModelAvailable, setRiskModelAvailable] = useState(false);
  const [riskError, setRiskError] = useState('');
  const [filter, setFilter] = useState('all');
  const [error, setError] = useState('');
  const [confirm, setConfirm] = useState(null);

  async function load() {
    if (!user?.hotel) return;
    try {
      const hotelRes = await api.get(`/hotels/${user.hotel}`);
      setHotel(hotelRes.data.hotel);
      const { data } = await api.get(`/bookings/hotel/${user.hotel}`, {
        params: filter === 'all' ? {} : { status: filter },
      });
      setBookings(data);
      setCancellationRisks({});
      setRiskError('');
      if (data.length) {
        try {
          const riskResponse = await api.post(`/ml/hotels/${user.hotel}/cancellation-risk`, {
            bookingIds: data.map((booking) => booking._id),
          });
          setRiskModelAvailable(riskResponse.data.modelAvailable);
          setCancellationRisks(Object.fromEntries(
            riskResponse.data.predictions.map((item) => [item.bookingId, item]),
          ));
        } catch {
          setRiskModelAvailable(false);
          setRiskError('Cancellation risk estimates are unavailable.');
        }
      } else {
        setRiskModelAvailable(false);
      }
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load bookings');
    }
  }

  useEffect(() => { load(); }, [user?.hotel, filter]);

  function requestCancel(booking) {
    setConfirm({
      title: 'Cancel this booking?',
      message: `This will cancel the booking for ${booking.customer?.name || 'the guest'} and release Room ${booking.room?.roomNumber || ''} for the selected dates. This action cannot be undone.`,
      action: async () => {
        try {
          await api.put(`/bookings/${booking._id}/cancel`);
          await load();
        } catch (err) {
          setError(err.response?.data?.message || 'Failed to cancel booking');
        }
      },
    });
  }

  async function confirmAction() {
    const action = confirm?.action;
    setConfirm(null);
    if (action) await action();
  }

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">Property operations</span>
          <h2>Manage Bookings</h2>
          <p>{hotel?.name || 'Your hotel'} — view and manage every customer reservation for your property.</p>
        </div>
        <div className="filter-pill-row">
          {['all', 'confirmed', 'cancelled'].map((status) => (
            <button key={status} className={`filter-pill ${filter === status ? 'active' : ''}`} onClick={() => setFilter(status)}>
              {status === 'all' ? 'All bookings' : status[0].toUpperCase() + status.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {error && <p className="error">{error}</p>}
      {riskError && <p className="muted">{riskError}</p>}
      {!riskModelAvailable && bookings.length > 0 && !riskError && (
        <p className="muted">Cancellation probability is unavailable until the model is trained.</p>
      )}

      <div className="stats-grid stats-grid-compact">
        <div className="stat-card"><span>Total shown</span><strong>{bookings.length}</strong></div>
        <div className="stat-card"><span>Confirmed</span><strong>{bookings.filter((b) => b.status === 'confirmed').length}</strong></div>
        <div className="stat-card"><span>Cancelled</span><strong>{bookings.filter((b) => b.status === 'cancelled').length}</strong></div>
      </div>

      <div className="table-wrap">
        <table className="table manage-bookings-table">
          <thead><tr><th>Customer</th><th>Room</th><th>Stay</th><th>Total</th><th>Status</th><th>Cancellation risk</th><th>Actions</th></tr></thead>
          <tbody>
            {bookings.length === 0 ? (
              <tr><td colSpan="7" className="empty-cell">No bookings found for this hotel.</td></tr>
            ) : bookings.map((b) => (
              <tr key={b._id}>
                <td><strong>{b.customer?.name || 'Guest'}</strong><br /><span className="muted">{b.customer?.email || ''}</span></td>
                <td>Room {b.room?.roomNumber || 'N/A'}<br /><span className="muted">{b.room?.type || ''}</span></td>
                <td>{b.checkIn ? new Date(b.checkIn).toLocaleDateString() : 'N/A'} → {b.checkOut ? new Date(b.checkOut).toLocaleDateString() : 'N/A'}<br /><span className="muted">{b.nights || 0} night(s)</span></td>
                <td><strong>₹{b.totalPrice ?? 0}</strong></td>
                <td><span className={b.status === 'confirmed' ? 'status-confirmed' : 'status-cancelled'}>{b.status || 'confirmed'}</span></td>
                <td>
                  {b.status !== 'confirmed'
                    ? '—'
                    : Number.isFinite(cancellationRisks[b._id]?.cancellationProbability)
                      ? `${(cancellationRisks[b._id].cancellationProbability * 100).toFixed(1)}%`
                      : 'Unavailable'}
                </td>
                <td>{b.status === 'confirmed' ? <button className="btn small danger" onClick={() => requestCancel(b)}>Cancel booking</button> : <span className="muted">No action</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ConfirmModal
        open={!!confirm}
        title={confirm?.title}
        message={confirm?.message}
        confirmText="Yes, cancel booking"
        danger
        onConfirm={confirmAction}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}
