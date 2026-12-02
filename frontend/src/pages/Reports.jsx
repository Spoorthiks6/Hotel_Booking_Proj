import { useEffect, useState } from 'react';
import api from '../api/axios';

export default function Reports() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    api.get('/ai/reports')
      .then(({ data }) => {
        if (!active) return;
        const localReports = JSON.parse(localStorage.getItem('stayEasyAiReports') || '[]');
        setReports(data.stored ? data.reports : localReports);
      })
      .catch((reason) => {
        if (active) setError(reason.response?.data?.detail || 'Could not load reports');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div><span className="eyebrow">Generative AI</span><h2>Reports</h2></div>
      </div>
      {error && <p className="error">{error}</p>}
      {loading ? <p className="muted">Loading reports…</p> : reports.length === 0 ? (
        <p className="muted">No reports have been generated in this browser yet.</p>
      ) : reports.map((item) => (
        <section className="staff-section-card" key={item.id}>
          <div className="section-heading-row">
            <h3>{item.fromDate} → {item.toDate}</h3>
            <small className="muted">{new Date(item.createdAt).toLocaleString()}</small>
          </div>
          <pre className="ai-output">{item.report}</pre>
        </section>
      ))}
    </div>
  );
}
