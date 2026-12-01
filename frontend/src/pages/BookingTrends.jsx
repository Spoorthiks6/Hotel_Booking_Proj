import { useEffect, useState } from 'react';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import DateRangeControls from '../components/DateRangeControls';

export default function BookingTrends() {
  const { user } = useAuth();
  const [dataSet, setDataSet] = useState(null);
  const [error, setError] = useState('');
  const [range, setRange] = useState(null);

  useEffect(() => {
    if (user?.hotel) {
      api
        .get(`/dashboard/${user.hotel}/booking-trends`, { params: range || {} })
        .then((res) => setDataSet(res.data))
        .catch((err) => setError(err.response?.data?.message || 'Failed to load'));
    }
  }, [user?.hotel, range]);

  if (error) return <p className="container error" style={{ padding: '20px' }}>{error}</p>;
  if (!dataSet) return <p className="container" style={{ padding: '20px' }}>Loading trends...</p>;

  const leadTimeLabels = ['<1 day', '1-3 days', '3-7 days', '1-2 wks', '2-4 wks', '1-3 mo', '3mo+'];
  const leadTimeData = (dataSet.bookingLeadTimeBuckets || [])
    .filter((b) => b._id !== 'other')
    .map((b, i) => ({ name: leadTimeLabels[i] || String(b._id), count: b.count }));

  const trendsData = dataSet.trends || [];

  return (
    <div className="container">
      <h2>Booking Trends</h2>
      <DateRangeControls onApply={setRange} />

      {/* Bookings per Day Chart Card */}
      <div style={{ background: '#ffffff', padding: '24px', borderRadius: 'var(--radius)', boxShadow: 'var(--shadow)', marginBottom: '30px', border: '1px solid #e2e8f0' }}>
        <h3 style={{ marginTop: 0, marginBottom: '16px', fontSize: '1.2rem', color: '#1e293b' }}>Bookings per Day</h3>
        
        {trendsData.length === 0 ? (
          <p style={{ color: '#64748b', textAlign: 'center', padding: '40px 0' }}>No daily booking data available yet.</p>
        ) : (
          <div style={{ width: '100%', height: '320px', minWidth: '0' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendsData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="_id" stroke="#64748b" />
                <YAxis stroke="#64748b" allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="totalBookings" stroke="#2563eb" strokeWidth={2} name="Total" />
                <Line type="monotone" dataKey="confirmed" stroke="#16a34a" strokeWidth={2} name="Confirmed" />
                <Line type="monotone" dataKey="cancelled" stroke="#dc2626" strokeWidth={2} name="Cancelled" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Booking Lead Time Chart Card */}
      <div style={{ background: '#ffffff', padding: '24px', borderRadius: 'var(--radius)', boxShadow: 'var(--shadow)', marginBottom: '30px', border: '1px solid #e2e8f0' }}>
        <h3 style={{ marginTop: 0, marginBottom: '16px', fontSize: '1.2rem', color: '#1e293b' }}>Booking Lead Time (days before check-in booking was made)</h3>
        
        {leadTimeData.length === 0 ? (
          <p style={{ color: '#64748b', textAlign: 'center', padding: '40px 0' }}>No lead time data available yet.</p>
        ) : (
          <div style={{ width: '100%', height: '320px', minWidth: '0' }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={leadTimeData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" stroke="#64748b" />
                <YAxis stroke="#64748b" allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#f59e0b" radius={[4, 4, 0, 0]} name="Bookings" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
}