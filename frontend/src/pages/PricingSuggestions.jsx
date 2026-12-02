import MLInsights from '../components/MLInsights';
import { useAuth } from '../context/AuthContext';
import { useEffect, useState } from 'react';
import api from '../api/axios';

export default function PricingSuggestions() {
  const { user } = useAuth();
  const [rooms, setRooms] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!user?.hotel) return;
    api.get(`/hotels/${user.hotel}`)
      .then(({ data }) => setRooms(data.rooms || []))
      .catch((reason) => setError(reason.response?.data?.detail || 'Failed to load rooms'));
  }, [user?.hotel]);

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div><span className="eyebrow">Machine learning</span><h2>Pricing Suggestions</h2></div>
      </div>
      {error && <p className="error">{error}</p>}
      {user?.hotel
        ? <MLInsights hotelId={user.hotel} rooms={rooms} />
        : <p className="muted">Create or join a hotel to request pricing suggestions.</p>}
    </div>
  );
}
