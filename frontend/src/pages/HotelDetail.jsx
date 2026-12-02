import { useEffect, useMemo, useState } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import API from '../api/axios';
import { useAuth } from '../context/AuthContext';
import ConfirmModal from '../components/ConfirmModal';

function todayString() {
  const d = new Date();
  const offset = d.getTimezoneOffset();
  return new Date(d.getTime() - offset * 60 * 1000).toISOString().slice(0, 10);
}

function formatDate(value, options = { day: '2-digit', month: 'short', year: 'numeric' }) {
  if (!value) return '—';
  return new Date(`${value}T00:00:00`).toLocaleDateString('en-IN', options);
}

function imageList(item) {
  return (item.images || []).map((image, index) => item.imageUrls?.[index] || image);
}

export default function HotelDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const today = todayString();
  const [hotel, setHotel] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [checkIn, setCheckIn] = useState(searchParams.get('checkIn') || '');
  const [checkOut, setCheckOut] = useState(searchParams.get('checkOut') || '');
  const [activeImage, setActiveImage] = useState(0);
  const [error, setError] = useState('');
  const [successBooking, setSuccessBooking] = useState(null);
  const [loadingAvailability, setLoadingAvailability] = useState(false);
  const [confirm, setConfirm] = useState(null);
  const [pendingRoomId, setPendingRoomId] = useState(searchParams.get('roomId') || '');
  const [roomActiveImages, setRoomActiveImages] = useState({});
  const [lightbox, setLightbox] = useState(null);

  const nights = useMemo(() => {
    if (!checkIn || !checkOut) return 0;
    const start = new Date(`${checkIn}T00:00:00`);
    const end = new Date(`${checkOut}T00:00:00`);
    return Math.max(0, Math.round((end - start) / 86400000));
  }, [checkIn, checkOut]);

  async function fetchHotelDates(nextCheckIn = checkIn, nextCheckOut = checkOut) {
    if (!nextCheckIn || !nextCheckOut || nextCheckOut <= nextCheckIn || nextCheckIn < today || nextCheckOut < today) return;
    setLoadingAvailability(true);
    try {
      const res = await API.get(`/hotels/${id}`, { params: { checkIn: nextCheckIn, checkOut: nextCheckOut } });
      setHotel(res.data.hotel || res.data);
      setRooms(res.data.rooms || []);
      setError('');
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to update room availability');
    } finally {
      setLoadingAvailability(false);
    }
  }

  async function fetchHotel() {
    try {
      const res = await API.get(`/hotels/${id}`, {
        params: checkIn && checkOut ? { checkIn, checkOut } : {},
      });
      setHotel(res.data.hotel || res.data);
      setRooms(res.data.rooms || []);
      if (checkIn && checkOut) setError('');
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to load hotel details');
    }
  }

  useEffect(() => { fetchHotel(); }, [id]);

  useEffect(() => {
    if (!hotel || !checkIn || !checkOut) return;
    if (checkIn < today || checkOut <= checkIn) return;
    const timer = setTimeout(() => fetchHotelDates(checkIn, checkOut), 120);
    return () => clearTimeout(timer);
  }, [checkIn, checkOut, id, hotel?._id]);

  useEffect(() => {
    if (!pendingRoomId || !rooms.length) return;
    const room = rooms.find((r) => String(r._id) === String(pendingRoomId));
    if (room && room.available !== false && !room.isBlocked && user?.role === 'customer') {
      setPendingRoomId('');
      requestBooking(room);
    }
  }, [rooms, user]);

  function handleDateChange(field, value) {
    setError('');
    if (field === 'checkIn') {
      setCheckIn(value);
      if (checkOut && value >= checkOut) setCheckOut('');
    } else {
      setCheckOut(value);
    }
  }

  function saveBookingReturn(roomId) {
    const path = `/hotels/${id}?checkIn=${encodeURIComponent(checkIn)}&checkOut=${encodeURIComponent(checkOut)}&roomId=${encodeURIComponent(roomId)}`;
    sessionStorage.setItem('returnAfterAuth', path);
    return path;
  }

  function requestBooking(room) {
    const token = localStorage.getItem('token');
    if (!token) {
      saveBookingReturn(room._id);
      navigate('/login', { state: { from: `/hotels/${id}?checkIn=${encodeURIComponent(checkIn)}&checkOut=${encodeURIComponent(checkOut)}&roomId=${room._id}` } });
      return;
    }

    if (!checkIn || !checkOut || nights <= 0) {
      setError('Please select valid check-in and check-out dates first.');
      return;
    }
    if (room.available === false || room.isBlocked) return;

    const total = room.quote?.totalPrice ?? room.basePrice * nights;
    setConfirm({ room, total });
  }

  async function confirmBooking() {
    const room = confirm?.room;
    setConfirm(null);
    if (!room) return;
    try {
      setError('');
      const res = await API.post('/bookings', { roomId: room._id, checkIn, checkOut });
      setSuccessBooking(res.data);
      setRooms((prev) => prev.map((r) => r._id === room._id ? { ...r, available: false } : r));
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to complete booking');
      await fetchHotelDates(checkIn, checkOut);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

  useEffect(() => {
    if (!lightbox) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') setLightbox(null);
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [lightbox]);

  if (error && !hotel) return <div className="container"><p className="error">{error}</p></div>;
  if (!hotel) return <div className="container"><p className="muted">Loading hotel...</p></div>;

  const hotelImages = imageList(hotel);
  const images = hotelImages?.length ? hotelImages : ['https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1400&q=85'];
  const rating = Number(hotel.avgRating || 0);
  const reviewCount = hotel.reviewCount || 0;

  return (
    <div className="hotel-detail-page">
      <section className="hotel-gallery">
        <div className="hotel-main-photo">
          <button type="button" className="gallery-main-image-button" onClick={() => setLightbox({ images, index: activeImage, title: hotel.name })} aria-label="View hotel image full screen"><img src={images[activeImage] || images[0]} alt={`${hotel.name} view ${activeImage + 1}`} /></button>
          <div className="gallery-overlay">
            <span className="gallery-count">{activeImage + 1} / {images.length}</span>
            <div className="hotel-title-block">
              <h1>{hotel.name}</h1>
              <p>{hotel.location?.city || hotel.city}, {hotel.location?.country || hotel.country || 'India'}{hotel.location?.address ? ` · ${hotel.location.address}` : ''}</p>
              <div className="rating-pill">★ {rating > 0 ? rating.toFixed(1) : 'New'} {reviewCount ? `(${reviewCount} reviews)` : '(No reviews yet)'}</div>
            </div>
          </div>
        </div>
        {images.length > 1 && (
          <div className="hotel-thumbnails">
            {images.map((image, index) => (
              <button key={`${image}-${index}`} className={activeImage === index ? 'active' : ''} onClick={() => setActiveImage(index)} type="button">
                <img src={image} alt={`${hotel.name} thumbnail ${index + 1}`} />
              </button>
            ))}
          </div>
        )}
      </section>

      {successBooking && (
        <div className="booking-success-card">
          <div className="success-check">✓</div>
          <div className="success-content">
            <span className="eyebrow">Reservation confirmed</span>
            <h3>Your stay is booked</h3>
            <p>Your room at <strong>{hotel.name}</strong> is confirmed.</p>
            <div className="booking-summary-grid">
              <div><span>Check-in</span><strong>{formatDate(checkIn, { weekday: 'short', day: '2-digit', month: 'short' })}</strong></div>
              <div><span>Check-out</span><strong>{formatDate(checkOut, { weekday: 'short', day: '2-digit', month: 'short' })}</strong></div>
              <div><span>Total</span><strong>₹{successBooking.booking?.totalPrice ?? successBooking.totalPrice ?? 'N/A'}</strong></div>
              <div><span>Booking ID</span><strong>{successBooking.booking?._id ?? successBooking._id ?? 'N/A'}</strong></div>
            </div>
            <div className="success-actions">
              {user?.role === 'customer' && <a href="/my-bookings" className="btn">View my bookings</a>}
              <button className="btn secondary" onClick={() => setSuccessBooking(null)}>Continue browsing</button>
            </div>
          </div>
        </div>
      )}

      <div className="hotel-intro">
        <div>
          <p className="hotel-description">{hotel.description}</p>
          {hotel.amenities?.length > 0 && <div className="amenity-list">{hotel.amenities.map((a) => <span key={a} className="amenity-chip">✓ {a}</span>)}</div>}
        </div>
      </div>

      <section className="stay-date-card">
        <div className="stay-date-heading">
          <div><span className="eyebrow">Your stay</span><h2>Choose your dates</h2><p>Availability updates automatically as soon as both dates are selected.</p></div>
          {nights > 0 && <div className="night-count">{nights} night{nights > 1 ? 's' : ''}</div>}
        </div>
        <div className="stay-date-controls">
          <div className="date-card">
            <label htmlFor="hotel-check-in"><span>CHECK-IN</span></label>
            <strong>{checkIn ? formatDate(checkIn, { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }) : 'Select date'}</strong>
            <input id="hotel-check-in" type="date" min={today} value={checkIn} onChange={(e) => handleDateChange('checkIn', e.target.value)} />
          </div>
          <div className="date-arrow">→</div>
          <div className="date-card">
            <label htmlFor="hotel-check-out"><span>CHECK-OUT</span></label>
            <strong>{checkOut ? formatDate(checkOut, { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }) : 'Select date'}</strong>
            <input id="hotel-check-out" type="date" min={checkIn || today} value={checkOut} onChange={(e) => handleDateChange('checkOut', e.target.value)} />
          </div>
          {loadingAvailability && <span className="availability-loading">Checking rooms…</span>}
        </div>
        {error && <p className="error">{error}</p>}
      </section>

      <section>
        <div className="section-heading-row"><div><span className="eyebrow">Rooms & rates</span><h2>Choose your room</h2></div><span className="muted">{checkIn && checkOut ? `${rooms.filter((r) => r.available && !r.isBlocked).length} available for your dates` : 'Select dates to see live availability'}</span></div>
        <div className="room-grid">
          {rooms.length > 0 ? rooms.map((room) => {
            const available = room.available !== false && !room.isBlocked;
            const total = room.quote?.totalPrice ?? room.basePrice * nights;
            return (
              <article key={room._id} className={`room-card ${!available ? 'room-unavailable' : ''}`}>
                {imageList(room).length > 0 ? (
                  <div className="room-gallery">
                    <button type="button" className="room-image-button" onClick={() => setLightbox({ images: imageList(room), index: roomActiveImages[room._id] || 0, title: `Room ${room.roomNumber}` })} aria-label={`View room ${room.roomNumber} image full screen`}><img className="room-image" src={imageList(room)[roomActiveImages[room._id] || 0]} alt={`Room ${room.roomNumber} view ${(roomActiveImages[room._id] || 0) + 1}`} onError={(e) => { e.currentTarget.src = 'https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1000&q=80'; }} /></button>
                    {imageList(room).length > 1 && <div className="room-mini-gallery">{imageList(room).slice(0, 4).map((image, i) => <button type="button" key={`${image}-${i}`} className={(roomActiveImages[room._id] || 0) === i ? 'active' : ''} onClick={() => setRoomActiveImages((prev) => ({ ...prev, [room._id]: i }))}><img src={image} alt={`Room ${room.roomNumber} thumbnail ${i + 1}`} onError={(e) => { e.currentTarget.style.display = 'none'; }} /></button>)}</div>}
                  </div>
                ) : <div className="room-image room-image-placeholder">ROOM {room.roomNumber}</div>}
                <div className="room-card-body">
                  <div className="room-card-title"><div><h3>{room.type?.[0]?.toUpperCase() + room.type?.slice(1)} Room</h3><p className="muted">Room {room.roomNumber} · {room.capacity} guest{room.capacity > 1 ? 's' : ''}</p></div><span className={available ? 'availability-badge available' : 'availability-badge unavailable'}>{available ? 'Available' : 'Not available'}</span></div>
                  <div className="room-price-row"><div><span className="muted">From</span><strong>₹{room.basePrice}<small>/night</small></strong></div>{nights > 0 && available && <div className="stay-total"><span>{nights} nights</span><strong>₹{total}</strong></div>}</div>
                  {checkIn && checkOut && !available && <p className="unavailable-note">This room is already booked or blocked for at least one selected night.</p>}
                  <button className="btn room-book-btn" onClick={() => requestBooking(room)} disabled={!available || !checkIn || !checkOut || loadingAvailability}>{available ? 'Reserve this room' : 'Unavailable for selected dates'}</button>
                </div>
              </article>
            );
          }) : <p className="muted">No rooms found for this hotel.</p>}
        </div>
      </section>

      <ConfirmModal
        open={!!confirm}
        title="Review your reservation"
        message={confirm ? `Room ${confirm.room.roomNumber} at ${hotel.name} is available for ${formatDate(checkIn)} to ${formatDate(checkOut)}. Your total is ₹${confirm.total}. Would you like to confirm this booking?` : ''}
        confirmText="Confirm booking"
        onConfirm={confirmBooking}
        onCancel={() => setConfirm(null)}
      />
      {lightbox && (
        <div className="image-lightbox" role="dialog" aria-modal="true" aria-label={`${lightbox.title} image viewer`} onClick={() => setLightbox(null)}>
          <button type="button" className="image-lightbox-close" onClick={() => setLightbox(null)} aria-label="Close image viewer">×</button>
          {lightbox.images.length > 1 && <button type="button" className="image-lightbox-nav prev" onClick={(e) => { e.stopPropagation(); setLightbox((current) => ({ ...current, index: (current.index - 1 + current.images.length) % current.images.length })); }} aria-label="Previous image">‹</button>}
          <div className="image-lightbox-content" onClick={(e) => e.stopPropagation()}>
            <img src={lightbox.images[lightbox.index]} alt={`${lightbox.title} enlarged view ${lightbox.index + 1}`} />
            <div className="image-lightbox-caption">{lightbox.title} · {lightbox.index + 1} / {lightbox.images.length}</div>
          </div>
          {lightbox.images.length > 1 && <button type="button" className="image-lightbox-nav next" onClick={(e) => { e.stopPropagation(); setLightbox((current) => ({ ...current, index: (current.index + 1) % current.images.length })); }} aria-label="Next image">›</button>}
        </div>
      )}
    </div>
  );
}
