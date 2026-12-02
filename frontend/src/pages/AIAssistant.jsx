import { useState } from 'react';
import api from '../api/axios';

export default function AIAssistant() {
  const [message, setMessage] = useState('');
  const [hotelId, setHotelId] = useState('');
  const [roomId, setRoomId] = useState('');
  const [city, setCity] = useState('');
  const [checkIn, setCheckIn] = useState('');
  const [checkOut, setCheckOut] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function send(event) {
    event.preventDefault();
    if (!message.trim()) return;
    setLoading(true);
    setError('');
    const userMessage = message.trim();
    setMessages((current) => [...current, { role: 'user', text: userMessage }]);
    setMessage('');
    try {
      const { data } = await api.post('/ai/chat', {
        message: userMessage,
        hotelId: hotelId || undefined,
        roomId: roomId || undefined,
        city: city || undefined,
        checkIn: checkIn || undefined,
        checkOut: checkOut || undefined,
      });
      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          text: data.answer,
          toolsUsed: data.toolsUsed,
          actionRequired: data.actionRequired,
        },
      ]);
    } catch (reason) {
      setError(reason.response?.data?.detail || 'The AI assistant is unavailable');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div><span className="eyebrow">Generative AI</span><h2>AI Assistant</h2></div>
      </div>
      {error && <p className="error">{error}</p>}
      <div className="chat-layout">
        <form className="staff-form-grid chat-filters" onSubmit={send}>
          <label>Hotel ID<input value={hotelId} onChange={(event) => setHotelId(event.target.value)} /></label>
          <label>Room ID<input value={roomId} onChange={(event) => setRoomId(event.target.value)} /></label>
          <label>City<input value={city} onChange={(event) => setCity(event.target.value)} /></label>
          <label>Check-in<input type="date" value={checkIn} onChange={(event) => setCheckIn(event.target.value)} /></label>
          <label>Check-out<input type="date" value={checkOut} onChange={(event) => setCheckOut(event.target.value)} /></label>
        </form>
        <div className="chat-window" aria-live="polite">
          {messages.length === 0 && (
            <p className="muted">Ask about hotel search, availability, a room price, your bookings, or staff occupancy.</p>
          )}
          {messages.map((item, index) => (
            <div className={`chat-message ${item.role}`} key={`${item.role}-${index}`}>
              <strong>{item.role === 'user' ? 'You' : 'Assistant'}</strong>
              <p>{item.text}</p>
              {item.toolsUsed?.length > 0 && (
                <small>Verified tools: {item.toolsUsed.join(', ')}</small>
              )}
              {item.actionRequired && (
                <small>Booking/cancellation actions require separate confirmation.</small>
              )}
            </div>
          ))}
          {loading && <p className="muted">Assistant is checking verified data…</p>}
        </div>
        <form className="chat-compose" onSubmit={send}>
          <input
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Ask about availability or a price…"
            maxLength={4000}
          />
          <button className="btn" type="submit" disabled={loading || !message.trim()}>Send</button>
        </form>
      </div>
    </div>
  );
}
