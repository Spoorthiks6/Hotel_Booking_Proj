import { useEffect, useState } from 'react';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import DateRangeControls from '../components/DateRangeControls';

export default function RevenueDashboard() {
  const { user } = useAuth();
  const [dataSet, setDataSet] = useState(null);
  const [error, setError] = useState('');
  const [range, setRange] = useState(null);

  useEffect(() => {
    if (!user?.hotel) return;
    const params = range ? range : {};
    api
      .get(`/dashboard/${user.hotel}/revenue`, { params })
      .then((res) => setDataSet(res.data))
      .catch((err) => setError(err.response?.data?.message || 'Failed to load'));
  }, [user?.hotel, range]);

  if (error) return <p className="error">{error}</p>;
  if (!dataSet) return <p>Loading...</p>;

  return (
    <div className="dashboard-page">
      <div className="page-heading"><div><span className="eyebrow">Financial performance</span><h2>Revenue Dashboard</h2><p>Revenue is recognised against the actual stay nights in the selected date range.</p></div></div>
      <DateRangeControls onApply={setRange} />
      <div className="stats-grid">
        <div className="stat stat-card"><span>Total Revenue</span><strong>₹{dataSet.totals.totalRevenue?.toFixed(0) || 0}</strong></div>
        <div className="stat stat-card"><span>Total Bookings</span><strong>{dataSet.totals.totalBookings || 0}</strong></div>
        <div className="stat stat-card"><span>Avg Booking Value</span><strong>₹{dataSet.totals.avgBookingValue?.toFixed(0) || 0}</strong></div>
      </div>

      <div className="chart-card"><h3>Revenue by Day</h3>
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={dataSet.revenueByDay}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="_id" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Line type="monotone" dataKey="revenue" stroke="#2563eb" name="Revenue (₹)" />
        </LineChart>
      </ResponsiveContainer></div>

      <div className="chart-card"><h3>Revenue by Room Type</h3>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={dataSet.revenueByRoomType}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="_id" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Bar dataKey="revenue" fill="#16a34a" name="Revenue (₹)" />
        </BarChart>
      </ResponsiveContainer></div>
    </div>
  );
}
