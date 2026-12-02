import { useEffect, useState } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

export default function GuestSegments() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!user?.hotel) {
      setLoading(false);
      return;
    }
    api.get(`/ml/hotels/${user.hotel}/guest-segments`)
      .then(({ data: response }) => setData(response))
      .catch((reason) => setError(reason.response?.data?.detail || 'Failed to load guest segments'))
      .finally(() => setLoading(false));
  }, [user?.hotel]);

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div><span className="eyebrow">Machine learning</span><h2>Guest Segments</h2></div>
      </div>
      {loading && <p className="muted">Loading segments…</p>}
      {error && <p className="error">{error}</p>}
      {data && !data.modelAvailable && (
        <p className="muted">Guest segmentation is unavailable until the model is trained.</p>
      )}
      {data?.segments?.length > 0 && (
        <div className="stats-grid">
          {data.segments.map((segment) => (
            <div className="stat-card" key={segment.clusterId}>
              <span>{segment.name}</span>
              <strong>{segment.guestCount} guests</strong>
              <small>
                Avg. {segment.meanBookingCount} bookings · {segment.meanNights} nights ·
                {' '}{segment.cancellationRate}% cancellation
              </small>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
