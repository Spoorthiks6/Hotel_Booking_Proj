import { useState } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

export default function UploadDataset() {
  const { user } = useAuth();
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function upload(event) {
    event.preventDefault();
    if (!file) return;
    setLoading(true);
    setError('');
    setResult(null);
    const form = new FormData();
    form.append('file', file);
    form.append('hotelId', user.hotel || '');
    try {
      const { data } = await api.post('/ai/datasets/validate', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setResult(data);
    } catch (reason) {
      setError(reason.response?.data?.detail || 'Dataset validation failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div><span className="eyebrow">Data operations</span><h2>Upload Dataset</h2></div>
      </div>
      {error && <p className="error">{error}</p>}
      <section className="staff-section-card">
        <form className="staff-form-grid" onSubmit={upload}>
          <label className="full-width">CSV file (maximum 5 MB)<input type="file" accept=".csv,text/csv" onChange={(event) => setFile(event.target.files?.[0] || null)} /></label>
          <div className="full-width"><button className="btn" type="submit" disabled={!file || !user.hotel || loading}>{loading ? 'Validating…' : 'Validate CSV'}</button></div>
          {!user.hotel && <p className="muted full-width">Select an assigned hotel before validating a dataset.</p>}
        </form>
        {result && (
          <div className="dataset-result">
            <h3>{result.valid ? 'Validation passed' : 'Validation needs review'}</h3>
            <p>Rows: {result.rows} · Dataset type: {result.datasetType || 'Unknown'} · Stored: {result.stored ? 'Yes' : 'No'}</p>
            {result.valid ? (
              <p className="muted">The CSV structure matches a supported schema. It was validated only and was not stored or mixed with existing data.</p>
            ) : (
              <p className="error">Missing columns: {Object.entries(result.missingColumns).map(([type, columns]) => `${type}: ${columns.join(', ')}`).join(' | ')}</p>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
