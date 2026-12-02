import { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

function dateOffset(days) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

export default function MLPredictions() {
  const { user } = useAuth();
  const [rooms, setRooms] = useState([]);
  const [roomId, setRoomId] = useState('');
  const [forecast, setForecast] = useState([]);
  const [risk, setRisk] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!user?.hotel) return;
    api.get(`/hotels/${user.hotel}`)
      .then(({ data }) => setRooms(data.rooms || []))
      .catch((reason) => setError(reason.response?.data?.detail || 'Failed to load rooms'));
  }, [user?.hotel]);

  async function loadPredictions(event) {
    event?.preventDefault();
    if (!roomId) return;
    setLoading(true);
    setError('');
    try {
      const suggestions = [];
      for (let offset = 0; offset < 14; offset += 2) {
        const checkIn = dateOffset(offset);
        const { data } = await api.post(`/ml/hotels/${user.hotel}/price-suggestion`, {
          roomId,
          checkIn,
          leadTimeDays: 30,
        });
        suggestions.push({
          date: checkIn,
          suggested: data.suggestedPrice,
          base: data.basePrice,
        });
      }
      setForecast(suggestions);

      const { data: bookings } = await api.get(`/bookings/hotel/${user.hotel}`, {
        params: { status: 'confirmed', limit: 100 },
      });
      const bookingIds = bookings.slice(0, 100).map((booking) => booking._id);
      if (bookingIds.length) {
        const riskResponse = await api.post(`/ml/hotels/${user.hotel}/cancellation-risk`, {
          bookingIds,
        });
        setRisk(riskResponse.data.predictions.map((item) => ({
          bookingId: item.bookingId.slice(-6),
          probability: item.cancellationProbability == null
            ? 0
            : Number((item.cancellationProbability * 100).toFixed(1)),
        })));
      } else {
        setRisk([]);
      }
    } catch (reason) {
      setError(reason.response?.data?.detail || 'Failed to calculate ML predictions');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (rooms.length && !roomId) setRoomId(rooms[0]._id);
  }, [rooms, roomId]);

  useEffect(() => {
    if (roomId) loadPredictions();
  }, [roomId]);

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">Machine learning</span>
          <h2>ML Predictions</h2>
          <p>Advisory demand forecast and confirmed-booking cancellation probabilities.</p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      <form className="search-bar" onSubmit={loadPredictions}>
        <label>
          Room
          <select value={roomId} onChange={(event) => setRoomId(event.target.value)}>
            {rooms.map((room) => (
              <option key={room._id} value={room._id}>Room {room.roomNumber}</option>
            ))}
          </select>
        </label>
        <button className="btn" type="submit" disabled={!roomId || loading}>
          {loading ? 'Calculating…' : 'Refresh predictions'}
        </button>
      </form>
      {loading && <p className="muted">Loading prediction data…</p>}
      <div className="chart-card">
        <h3>Suggested nightly price / demand proxy</h3>
        {forecast.length ? (
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={forecast}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="date" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="base" name="Base price" stroke="#94a3b8" />
              <Line type="monotone" dataKey="suggested" name="ML/rule suggestion" stroke="#1f4ed8" />
            </LineChart>
          </ResponsiveContainer>
        ) : <p className="muted">No forecast values available.</p>}
      </div>
      <div className="chart-card">
        <h3>Cancellation risk for confirmed bookings</h3>
        {risk.length ? (
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={risk}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="bookingId" />
              <YAxis unit="%" />
              <Tooltip />
              <Bar dataKey="probability" name="Cancellation probability" fill="#dc2626" />
            </BarChart>
          </ResponsiveContainer>
        ) : <p className="muted">No confirmed bookings or trained cancellation model is available.</p>}
      </div>
    </div>
  );
}
