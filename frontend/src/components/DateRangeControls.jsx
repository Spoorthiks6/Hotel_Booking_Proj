import { useState } from 'react';

function todayString() {
  const d = new Date();
  const offset = d.getTimezoneOffset();
  const local = new Date(d.getTime() - offset * 60 * 1000);
  return local.toISOString().slice(0, 10);
}

function addDays(dateString, days) {
  const d = new Date(`${dateString}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export default function DateRangeControls({ onApply, initialDays = 29 }) {
  const today = todayString();
  const [from, setFrom] = useState(addDays(today, -initialDays));
  const [to, setTo] = useState(today);

  function submit(e) {
    e.preventDefault();
    if (from > to) return;
    onApply({ from, to });
  }

  return (
    <form className="search-bar analytics-date-controls" onSubmit={submit}>
      <div className="date-range-title">
        <span className="eyebrow">Date range</span>
        <strong>Select any period</strong>
      </div>
      <label>From<input type="date" value={from} max={to} onChange={(e) => setFrom(e.target.value)} required /></label>
      <label>To<input type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} required /></label>
      <button className="btn" type="submit">Apply date range</button>
    </form>
  );
}
