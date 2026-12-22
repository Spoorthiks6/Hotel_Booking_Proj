import { useEffect, useState } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

function today() {
  return new Date().toISOString().slice(0, 10);
}

function addDays(days) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

export default function AIReports() {
  const { user, hotels, selectHotel } = useAuth();
  const [hotelId, setHotelId] = useState('');
  const [fromDate, setFromDate] = useState(addDays(-30));
  const [toDate, setToDate] = useState(today());
  const [report, setReport] = useState('');
  const [content, setContent] = useState('');
  const [reviewId, setReviewId] = useState('');
  const [tone, setTone] = useState('professional');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (user?.hotel) setHotelId(user.hotel);
  }, [user?.hotel]);

  async function generateReport(event) {
    event.preventDefault();
    setLoading(true);
    setError('');
    setReport('');
    try {
      const { data } = await api.post('/ai/reports', {
        hotelId,
        fromDate,
        toDate,
      });
      setReport(data.report);
      if (!data.stored) {
        const saved = JSON.parse(localStorage.getItem('stayEasyAiReports') || '[]');
        saved.unshift({
          id: Date.now(),
          hotelId,
          fromDate,
          toDate,
          report: data.report,
          createdAt: new Date().toISOString(),
        });
        localStorage.setItem('stayEasyAiReports', JSON.stringify(saved.slice(0, 20)));
      }
    } catch (reason) {
      setError(reason.response?.data?.detail || 'Report generation failed');
    } finally {
      setLoading(false);
    }
  }

  async function generateDescription() {
    setLoading(true);
    setError('');
    try {
      const { data } = await api.post('/ai/content/hotel-description', { hotelId, tone });
      setContent(data.draft);
    } catch (reason) {
      setError(reason.response?.data?.detail || 'Description generation failed');
    } finally {
      setLoading(false);
    }
  }

  async function generateReviewReply() {
    if (!reviewId) {
      setError('Enter a review ID to draft a reply.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const { data } = await api.post('/ai/content/review-reply', {
        hotelId,
        reviewId,
        tone,
      });
      setContent(data.draft);
    } catch (reason) {
      setError(reason.response?.data?.detail || 'Review-reply generation failed');
    } finally {
      setLoading(false);
    }
  }

  async function summarizeGuests() {
    setLoading(true);
    setError('');
    try {
      const { data } = await api.post('/ai/content/guest-summary', { hotelId });
      setContent(data.summary);
    } catch (reason) {
      setError(reason.response?.data?.detail || 'Guest summary failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div><span className="eyebrow">Generative AI</span><h2>AI Reports and Content</h2></div>
      </div>
      {error && <p className="error">{error}</p>}
      <section className="staff-section-card">
        <form className="staff-form-grid" onSubmit={generateReport}>
          <label>Hotel
            <select
              value={hotelId}
              onChange={(event) => {
                setHotelId(event.target.value);
                selectHotel(event.target.value);
              }}
              required
            >
              <option value="" disabled>Select a hotel</option>
              {hotels.map((hotel) => (
                <option key={hotel._id} value={hotel._id}>{hotel.name}</option>
              ))}
            </select>
          </label>
          <label>From<input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} required /></label>
          <label>To<input type="date" value={toDate} onChange={(event) => setToDate(event.target.value)} required /></label>
          <div className="full-width"><button className="btn" type="submit" disabled={loading || !hotelId}>{loading ? 'Generating…' : 'Generate analytics report'}</button></div>
        </form>
        {report && <pre className="ai-output">{report}</pre>}
      </section>
      <section className="staff-section-card">
        <div className="section-heading-row"><h3>AI content drafts</h3></div>
        <div className="staff-form-grid">
          <label>Tone<select value={tone} onChange={(event) => setTone(event.target.value)}><option value="professional">Professional</option><option value="friendly">Friendly</option><option value="luxury">Luxury</option><option value="apologetic">Apologetic</option></select></label>
          <label>Review ID<input value={reviewId} onChange={(event) => setReviewId(event.target.value)} placeholder="Required for reply draft" /></label>
          <div className="full-width action-stack">
            <button className="btn" type="button" disabled={loading || !hotelId} onClick={generateDescription}>Generate hotel description</button>
            <button className="btn secondary" type="button" disabled={loading || !hotelId} onClick={generateReviewReply}>Draft review reply</button>
            <button className="btn secondary" type="button" disabled={loading || !hotelId} onClick={summarizeGuests}>Summarize what guests say</button>
          </div>
        </div>
        {content && (
          <div className="ai-output">
            <strong>Human review required</strong>
            <pre>{content}</pre>
          </div>
        )}
      </section>
    </div>
  );
}
