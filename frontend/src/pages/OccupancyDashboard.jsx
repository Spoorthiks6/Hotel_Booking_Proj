import { useEffect, useState } from 'react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import DateRangeControls from '../components/DateRangeControls';

export default function OccupancyDashboard() {
  const { user } = useAuth();
  const [dataSet, setDataSet] = useState(null);
  const [error, setError] = useState('');
  const [range, setRange] = useState(null);

  useEffect(() => {
    if (!user?.hotel) return;
    api
      .get(`/dashboard/${user.hotel}/occupancy`, { params: range || {} })
      .then((res) =>
        setDataSet({
          ...res.data,
          daily: res.data.daily.map((d) => ({ ...d, date: new Date(d.date).toLocaleDateString() })),
        })
      )
      .catch((err) => setError(err.response?.data?.message || 'Failed to load'));
  }, [user?.hotel, range]);

  if (error) return <p className="error">{error}</p>;
  if (!dataSet) return <p>Loading...</p>;

  return (
    <div>
      <h2>Occupancy Dashboard</h2>
      <DateRangeControls onApply={setRange} />
      <div className="stat"><span>Average Occupancy</span><strong>{dataSet.avgOccupancy}%</strong></div>

      <h3>Daily Occupancy %</h3>
      <ResponsiveContainer width="100%" height={300}>
        <AreaChart data={dataSet.daily}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="date" />
          <YAxis domain={[0, 100]} />
          <Tooltip />
          <Area type="monotone" dataKey="occupancyPct" stroke="#7c3aed" fill="#c4b5fd" name="Occupancy %" />
        </AreaChart>
      </ResponsiveContainer>

      <table className="table">
        <thead><tr><th>Date</th><th>Occupancy %</th><th>Booked / Total Rooms</th></tr></thead>
        <tbody>
          {dataSet.daily.map((d) => (
            <tr key={d.date}>
              <td>{d.date}</td>
              <td>{d.occupancyPct}%</td>
              <td>{d.bookedRooms} / {d.totalRooms}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
