import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';
import ConfirmModal from '../components/ConfirmModal';
import MLInsights from '../components/MLInsights';

function todayString() {
  const d = new Date();
  const offset = d.getTimezoneOffset();
  return new Date(d.getTime() - offset * 60 * 1000).toISOString().slice(0, 10);
}
function addDays(dateString, days) {
  const d = new Date(`${dateString}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}
function splitUrls(value) { return value.split(/\n|,/).map((x) => x.trim()).filter(Boolean); }
function splitImageEntries(value) { return value.split(/\n/).map((x) => x.trim()).filter(Boolean); }
const LOCAL_MEDIA_FALLBACK = import.meta.env.VITE_LOCAL_MEDIA_FALLBACK === 'true';

function fileToDataUrl(file) {
  if (!file.type.startsWith('image/') || file.size > 900 * 1024) {
    throw new Error('Local fallback accepts images smaller than 900 KB each.');
  }
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error(`Could not read ${file.name}`));
    reader.readAsDataURL(file);
  });
}

async function uploadImages(fileList, hotelId, scope, roomId) {
  const images = [];
  for (const file of Array.from(fileList || [])) {
    const form = new FormData();
    form.append('hotelId', hotelId);
    form.append('scope', scope);
    if (roomId) form.append('roomId', roomId);
    form.append('file', file);
    try {
      const { data } = await api.post('/media/images', form);
      images.push(data.image);
    } catch (reason) {
      if (
        LOCAL_MEDIA_FALLBACK
        && reason.response?.status === 503
        && reason.response?.data?.detail === 'S3 storage is not configured'
      ) {
        images.push(await fileToDataUrl(file));
      } else {
        throw reason;
      }
    }
  }
  return images;
}


export default function StaffHome() {
  const { user, hotelsLoading, hotelsError } = useAuth();
  const [hotel, setHotel] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [overrides, setOverrides] = useState([]);
  const [calendar, setCalendar] = useState(null);
  const [error, setError] = useState('');
  const today = todayString();
  const [confirm, setConfirm] = useState(null);
  const [hotelForm, setHotelForm] = useState({ name: '', city: '', country: '', address: '', description: '', amenities: '', images: '' });
  const [roomForm, setRoomForm] = useState({ roomNumber: '', type: 'double', basePrice: '', capacity: 2, images: '' });
  const [editingRoom, setEditingRoom] = useState(null);
  const [overrideForm, setOverrideForm] = useState({ roomId: '', startDate: today, endDate: today, adjustmentType: 'percentage', value: '', reason: '' });
  const [calendarFrom, setCalendarFrom] = useState(today);
  const [calendarTo, setCalendarTo] = useState(addDays(today, 6));
  const hotelId = user?.hotel;

  async function loadHotelData(id) {
    const { data } = await api.get(`/hotels/${id}`);
    setHotel(data.hotel);
    setRooms(data.rooms || []);
    const o = await api.get(`/price-overrides/hotel/${id}`);
    setOverrides(o.data);
    setHotelForm({
      name: data.hotel.name || '', city: data.hotel.location?.city || '', country: data.hotel.location?.country || '', address: data.hotel.location?.address || '',
      description: data.hotel.description || '', amenities: (data.hotel.amenities || []).join(', '), images: (data.hotel.images || []).join('\n'),
    });
  }

  async function loadCalendar(id = hotelId) {
    if (!id || !calendarFrom || !calendarTo) return;
    if (calendarTo < calendarFrom) { setError('Calendar end date must be on or after start date.'); return; }
    try {
      const { data } = await api.get(`/bookings/hotel/${id}/calendar`, { params: { from: calendarFrom, to: calendarTo } });
      setCalendar(data);
    } catch (e) { setError(e.response?.data?.message || 'Failed to load calendar'); }
  }

  useEffect(() => {
    setError('');
    setHotel(null);
    setRooms([]);
    setOverrides([]);
    setCalendar(null);
    if (hotelId) {
      loadHotelData(hotelId).catch((e) => setError(e.response?.data?.detail || e.response?.data?.message || 'Failed to load hotel'));
    }
  }, [hotelId]);
  useEffect(() => { if (hotelId && hotel) loadCalendar(hotelId); }, [hotelId, hotel, calendarFrom, calendarTo]);


  async function appendHotelFiles(fileList) {
    try {
      const images = await uploadImages(fileList, hotelId, 'hotel');
      if (images.length) setHotelForm((prev) => ({ ...prev, images: [...splitImageEntries(prev.images), ...images].join('\n') }));
    } catch (err) { setError(err.response?.data?.detail || err.message || 'Image upload failed'); }
  }

  async function appendRoomFiles(fileList) {
    try {
      const images = await uploadImages(fileList, hotelId, 'room');
      if (images.length) setRoomForm((prev) => ({ ...prev, images: [...splitImageEntries(prev.images), ...images].join('\n') }));
    } catch (err) { setError(err.response?.data?.detail || err.message || 'Image upload failed'); }
  }

  async function appendEditingRoomFiles(roomId, fileList) {
    try {
      const images = await uploadImages(fileList, hotelId, 'room', roomId);
      if (images.length) setEditingRoom((prev) => ({ ...prev, [roomId]: { ...prev[roomId], images: [...splitImageEntries(prev[roomId].images), ...images].join('\n') } }));
    } catch (err) { setError(err.response?.data?.detail || err.message || 'Image upload failed'); }
  }

  async function createHotel(e) {
    e.preventDefault(); setError('');
    try {
      const { data } = await api.post('/hotels', {
        name: hotelForm.name, description: hotelForm.description,
        location: { city: hotelForm.city, country: hotelForm.country, address: hotelForm.address },
        amenities: splitUrls(hotelForm.amenities), images: splitImageEntries(hotelForm.images),
      });
      const updatedUser = { ...user, hotel: data._id };
      localStorage.setItem('userInfo', JSON.stringify(updatedUser));
      window.location.reload();
    } catch (err) { setError(err.response?.data?.message || 'Failed to create hotel'); }
  }

  async function updateHotel(e) {
    e.preventDefault(); setError('');
    try {
      await api.put(`/hotels/${hotelId}`, {
        name: hotelForm.name, description: hotelForm.description,
        location: { city: hotelForm.city, country: hotelForm.country, address: hotelForm.address },
        amenities: splitUrls(hotelForm.amenities), images: splitImageEntries(hotelForm.images),
      });
      await loadHotelData(hotelId);
    } catch (err) { setError(err.response?.data?.message || 'Failed to update hotel profile'); }
  }

  async function addRoom(e) {
    e.preventDefault(); setError('');
    try {
      await api.post(`/hotels/${hotelId}/rooms`, { ...roomForm, images: splitImageEntries(roomForm.images) });
      setRoomForm({ roomNumber: '', type: 'double', basePrice: '', capacity: 2, images: '' });
      await loadHotelData(hotelId);
    } catch (err) { setError(err.response?.data?.message || 'Failed to add room'); }
  }

  async function saveRoom(room, patch) {
    setError('');
    try {
      await api.put(`/rooms/${room._id}`, patch);
      setEditingRoom(null);
      await loadHotelData(hotelId);
    } catch (err) { setError(err.response?.data?.message || 'Failed to update room'); }
  }

  async function changePrice(roomId, newPrice) {
    try { await api.put(`/rooms/${roomId}/price`, { basePrice: Number(newPrice) }); await loadHotelData(hotelId); }
    catch (err) { setError(err.response?.data?.message || 'Failed to change price'); }
  }

  function requestBlock(room) {
    setConfirm({
      title: room.isBlocked ? 'Unblock this room?' : 'Block this room?',
      message: room.isBlocked ? `Room ${room.roomNumber} will become available for booking again.` : `Room ${room.roomNumber} will be removed from availability for all dates until you unblock it.`,
      confirmText: room.isBlocked ? 'Yes, unblock room' : 'Yes, block room',
      action: async () => {
        try {
          await api.put(`/rooms/${room._id}/block`, { isBlocked: !room.isBlocked, blockReason: !room.isBlocked ? 'Maintenance' : '' });
          await loadHotelData(hotelId);
        } catch (err) { setError(err.response?.data?.message || 'Failed to update room'); }
      },
    });
  }

  async function createOverride(e) {
    e.preventDefault(); setError('');
    try {
      await api.post('/price-overrides', { hotelId, roomId: overrideForm.roomId || undefined, startDate: overrideForm.startDate, endDate: overrideForm.endDate, adjustmentType: overrideForm.adjustmentType, value: Number(overrideForm.value), reason: overrideForm.reason });
      setOverrideForm({ roomId: '', startDate: today, endDate: today, adjustmentType: 'percentage', value: '', reason: '' });
      await loadHotelData(hotelId);
    } catch (err) { setError(err.response?.data?.message || 'Failed to create price override'); }
  }

  function requestDeleteOverride(override) {
    setConfirm({
      title: 'Delete price override?',
      message: `The manual price adjustment for ${new Date(override.startDate).toLocaleDateString()} to ${new Date(override.endDate).toLocaleDateString()} will be removed.`,
      confirmText: 'Delete override', danger: true,
      action: async () => { try { await api.delete(`/price-overrides/${override._id}`); await loadHotelData(hotelId); } catch (err) { setError(err.response?.data?.message || 'Failed to delete price override'); } },
    });
  }

  async function confirmAction() {
    const action = confirm?.action; setConfirm(null); if (action) await action();
  }

  if (hotelsLoading) return <p className="container muted">Loading your hotels...</p>;
  if (hotelsError) return <p className="container error" role="alert">{hotelsError}</p>;

  if (!hotelId) {
    return (
      <div className="form-page staff-create-page">
        <span className="eyebrow">Property setup</span><h2>Create your hotel</h2>
        <p className="muted">No hotel is linked to this account yet. Create a property to enable staff bookings, dashboards, and pricing tools.</p>
        {error && <p className="error">{error}</p>}
        <form onSubmit={createHotel}>
          <label>Hotel name<input placeholder="Hotel name" value={hotelForm.name} onChange={(e) => setHotelForm({ ...hotelForm, name: e.target.value })} required /></label>
          <label>City<input placeholder="City" value={hotelForm.city} onChange={(e) => setHotelForm({ ...hotelForm, city: e.target.value })} required /></label>
          <label>Country<input placeholder="Country" value={hotelForm.country} onChange={(e) => setHotelForm({ ...hotelForm, country: e.target.value })} required /></label>
          <label>Address<input placeholder="Address" value={hotelForm.address} onChange={(e) => setHotelForm({ ...hotelForm, address: e.target.value })} /></label>
          <label>Amenities<textarea placeholder="Free WiFi, Pool, Breakfast" value={hotelForm.amenities} onChange={(e) => setHotelForm({ ...hotelForm, amenities: e.target.value })} /></label>
          <div className="full-width">Hotel images<textarea placeholder="One image URL per line (optional)" value={hotelForm.images} onChange={(e) => setHotelForm({ ...hotelForm, images: e.target.value })} /><small>Create the hotel first, then add private S3 photos from the hotel profile editor.</small></div>
          <label>Description<textarea placeholder="Describe your property" value={hotelForm.description} onChange={(e) => setHotelForm({ ...hotelForm, description: e.target.value })} rows="4" /></label>
          <button className="btn" type="submit">Create hotel</button>
        </form>
      </div>
    );
  }
  if (!hotel) {
    return error
      ? <p className="container error" role="alert">{error}</p>
      : <p className="container muted">Loading hotel dashboard...</p>;
  }

  return (
    <div className="dashboard-page">
      <div className="staff-hero">
        <div><span className="eyebrow">Property operations</span><h2>Staff Dashboard</h2><p>{hotel.name} · Manage your property's rooms, bookings, pricing and content.</p></div>
        <div className="staff-hero-badge">{hotel.location?.city || 'Property'} · Staff access</div>
      </div>
      <p className="muted">You can only manage data belonging to your assigned hotel.</p>
      {error && <p className="error">{error}</p>}

      <div className="dash-links dashboard-nav">
        <Link className="btn" to="/staff/bookings">Manage Bookings</Link>
        <Link className="btn" to="/staff/revenue">Revenue Dashboard</Link>
        <Link className="btn" to="/staff/occupancy">Occupancy Dashboard</Link>
        <Link className="btn" to="/staff/trends">Booking Trends</Link>
        <Link className="btn" to="/staff/cancellations">Cancellation Analysis</Link>
        <Link className="btn" to="/staff/ml-predictions">ML Predictions</Link>
        <Link className="btn" to="/staff/pricing-suggestions">Pricing Suggestions</Link>
        <Link className="btn" to="/staff/guest-segments">Guest Segments</Link>
        <Link className="btn" to="/staff/ai-reports">AI Reports</Link>
        <Link className="btn" to="/staff/upload-dataset">Upload Dataset</Link>
        <Link className="btn" to="/staff/reports">Reports</Link>
      </div>

      <section className="staff-section-card">
        <div className="section-heading-row"><div><span className="eyebrow">Property content</span><h2>Hotel Profile</h2><p className="muted">Manage the details and gallery guests see on the hotel page.</p></div></div>
        <form className="staff-form-grid" onSubmit={updateHotel}>
          <label>Hotel name<input value={hotelForm.name} onChange={(e) => setHotelForm({ ...hotelForm, name: e.target.value })} required /></label>
          <label>City<input value={hotelForm.city} onChange={(e) => setHotelForm({ ...hotelForm, city: e.target.value })} required /></label>
          <label>Country<input value={hotelForm.country} onChange={(e) => setHotelForm({ ...hotelForm, country: e.target.value })} required /></label>
          <label>Address<input value={hotelForm.address} onChange={(e) => setHotelForm({ ...hotelForm, address: e.target.value })} /></label>
          <label className="full-width">Amenities<input value={hotelForm.amenities} onChange={(e) => setHotelForm({ ...hotelForm, amenities: e.target.value })} /></label>
          <div className="full-width">Hotel gallery<textarea rows="4" placeholder="One image URL per line (optional)" value={hotelForm.images} onChange={(e) => setHotelForm({ ...hotelForm, images: e.target.value })} /><label className="file-upload-button"><span>＋ Choose hotel photos</span><input className="image-file-input" type="file" accept="image/*" multiple onChange={(e) => appendHotelFiles(e.target.files)} /></label><small>Upload images directly or paste URLs. The first image is the cover image.</small></div>
          <label className="full-width">Description<textarea value={hotelForm.description} onChange={(e) => setHotelForm({ ...hotelForm, description: e.target.value })} rows="4" /></label>
          <div className="full-width"><button className="btn" type="submit">Save hotel profile</button></div>
        </form>
        {hotel.images?.length > 0 && <div className="staff-image-preview">{hotel.images.map((image, i) => <img key={`${image}-${i}`} src={hotel.imageUrls?.[i] || image} alt={`Hotel gallery ${i + 1}`} />)}</div>}
      </section>

      <section className="staff-section-card">
        <div className="section-heading-row"><div><span className="eyebrow">Inventory</span><h2>Add a room</h2><p className="muted">Add room details and the images guests should see.</p></div></div>
        <form className="staff-form-grid" onSubmit={addRoom}>
          <label>Room number<input placeholder="101" value={roomForm.roomNumber} onChange={(e) => setRoomForm({ ...roomForm, roomNumber: e.target.value })} required /></label>
          <label>Type<select value={roomForm.type} onChange={(e) => setRoomForm({ ...roomForm, type: e.target.value })}><option value="single">Single</option><option value="double">Double</option><option value="deluxe">Deluxe</option><option value="suite">Suite</option></select></label>
          <label>Base price (₹)<input type="number" min="0" value={roomForm.basePrice} onChange={(e) => setRoomForm({ ...roomForm, basePrice: e.target.value })} required /></label>
          <label>Capacity<input type="number" min="1" value={roomForm.capacity} onChange={(e) => setRoomForm({ ...roomForm, capacity: e.target.value })} /></label>
          <div className="full-width">Room images<textarea rows="3" placeholder="One image URL per line (optional)" value={roomForm.images} onChange={(e) => setRoomForm({ ...roomForm, images: e.target.value })} /><label className="file-upload-button"><span>＋ Choose room photos</span><input className="image-file-input" type="file" accept="image/*" multiple onChange={(e) => appendRoomFiles(e.target.files)} /></label><small>Upload room photos directly or paste image URLs.</small></div>
          <div className="full-width"><button className="btn" type="submit">Add room</button></div>
        </form>
      </section>

      <section className="staff-section-card">
        <div className="section-heading-row"><div><span className="eyebrow">Inventory management</span><h2>Rooms</h2></div></div>
        <div className="table-wrap"><table className="table"><thead><tr><th>Room</th><th>Type</th><th>Price</th><th>Images</th><th>Status</th><th>Actions</th></tr></thead><tbody>
          {rooms.length === 0 ? <tr><td colSpan="6" className="empty-cell">No rooms added yet.</td></tr> : rooms.map((room) => {
            const edit = editingRoom?.[room._id];
            return <tr key={room._id}>
              <td>{edit ? <input value={edit.roomNumber} onChange={(e) => setEditingRoom({ ...editingRoom, [room._id]: { ...edit, roomNumber: e.target.value } })} /> : <strong>{room.roomNumber}</strong>}</td>
              <td>{edit ? <select value={edit.type} onChange={(e) => setEditingRoom({ ...editingRoom, [room._id]: { ...edit, type: e.target.value } })}><option value="single">Single</option><option value="double">Double</option><option value="deluxe">Deluxe</option><option value="suite">Suite</option></select> : room.type}</td>
              <td><input type="number" min="0" defaultValue={room.basePrice} className="table-input" onBlur={(e) => e.target.value !== String(room.basePrice) && changePrice(room._id, e.target.value)} /></td>
              <td>{edit ? <><textarea rows="3" value={edit.images} onChange={(e) => setEditingRoom({ ...editingRoom, [room._id]: { ...edit, images: e.target.value } })} /><label className="file-upload-button compact"><span>＋ Add photos</span><input className="image-file-input" type="file" accept="image/*" multiple onChange={(e) => appendEditingRoomFiles(room._id, e.target.files)} /></label></> : <span>{room.images?.length || 0} photo(s)</span>}</td>
              <td><span className={room.isBlocked ? 'status-cancelled' : 'status-confirmed'}>{room.isBlocked ? `Blocked${room.blockReason ? ` · ${room.blockReason}` : ''}` : 'Active'}</span></td>
              <td><div className="action-stack">
                {edit ? <><button className="btn small" onClick={() => saveRoom(room, { roomNumber: edit.roomNumber, type: edit.type, capacity: edit.capacity, images: splitImageEntries(edit.images) })}>Save</button><button className="btn small secondary" onClick={() => setEditingRoom(null)}>Cancel</button></> : <button className="btn small" onClick={() => setEditingRoom({ [room._id]: { roomNumber: room.roomNumber, type: room.type, capacity: room.capacity, images: (room.images || []).join('\n') } })}>Edit room</button>}
                <button className="btn small danger" onClick={() => requestBlock(room)}>{room.isBlocked ? 'Unblock' : 'Block room'}</button>
              </div></td>
            </tr>;
          })}
        </tbody></table></div>
      </section>

      <section className="staff-section-card">
        <div className="section-heading-row"><div><span className="eyebrow">Pricing</span><h2>Manual Price Overrides</h2><p className="muted">Overrides are layered on top of dynamic pricing for festivals, events and special dates.</p></div></div>
        <form className="staff-form-grid" onSubmit={createOverride}>
          <label>Room<select value={overrideForm.roomId} onChange={(e) => setOverrideForm({ ...overrideForm, roomId: e.target.value })}><option value="">All rooms</option>{rooms.map((room) => <option key={room._id} value={room._id}>Room {room.roomNumber}</option>)}</select></label>
          <label>From<input type="date" min={today} value={overrideForm.startDate} onChange={(e) => setOverrideForm({ ...overrideForm, startDate: e.target.value })} required /></label>
          <label>To<input type="date" min={overrideForm.startDate || today} value={overrideForm.endDate} onChange={(e) => setOverrideForm({ ...overrideForm, endDate: e.target.value })} required /></label>
          <label>Adjustment<select value={overrideForm.adjustmentType} onChange={(e) => setOverrideForm({ ...overrideForm, adjustmentType: e.target.value })}><option value="percentage">Percentage %</option><option value="fixed">Fixed ₹ / night</option></select></label>
          <label>Value<input type="number" min="0" value={overrideForm.value} onChange={(e) => setOverrideForm({ ...overrideForm, value: e.target.value })} required /></label>
          <label>Reason<input placeholder="Festival / event" value={overrideForm.reason} onChange={(e) => setOverrideForm({ ...overrideForm, reason: e.target.value })} /></label>
          <div className="full-width"><button className="btn" type="submit">Add override</button></div>
        </form>
        <div className="table-wrap"><table className="table"><thead><tr><th>Room</th><th>Date range</th><th>Adjustment</th><th>Reason</th><th>Action</th></tr></thead><tbody>
          {overrides.length === 0 ? <tr><td colSpan="5" className="empty-cell">No manual overrides.</td></tr> : overrides.map((o) => <tr key={o._id}><td>{o.room ? `Room ${o.room.roomNumber}` : 'All rooms'}</td><td>{new Date(o.startDate).toLocaleDateString()} → {new Date(o.endDate).toLocaleDateString()}</td><td>{o.adjustmentType === 'percentage' ? `+${o.value}%` : `+₹${o.value}/night`}</td><td>{o.reason || '—'}</td><td><button className="btn small danger" onClick={() => requestDeleteOverride(o)}>Delete</button></td></tr>)}
        </tbody></table></div>
      </section>

      <MLInsights hotelId={hotelId} rooms={rooms} />

      <section className="staff-section-card">
        <div className="section-heading-row"><div><span className="eyebrow">Operations</span><h2>Room × Date Calendar</h2></div></div>
        <div className="search-bar"><label>From<input type="date" min={today} value={calendarFrom} onChange={(e) => setCalendarFrom(e.target.value)} /></label><label>To<input type="date" min={calendarFrom || today} value={calendarTo} onChange={(e) => setCalendarTo(e.target.value)} /></label><button className="btn" type="button" onClick={() => loadCalendar(hotelId)}>Refresh calendar</button></div>
        {calendar && <div className="table-wrap"><table className="table calendar-table"><thead><tr><th className="sticky-col">Room</th>{calendar.dates.map((date) => <th key={date}>{new Date(date).toLocaleDateString(undefined, { day: '2-digit', month: 'short' })}</th>)}</tr></thead><tbody>{calendar.calendar.map((row) => <tr key={row.room._id}><td className="sticky-col"><strong>Room {row.room.roomNumber}</strong><br /><span className="muted">{row.room.type}</span></td>{row.dates.map((cell) => <td key={cell.date} className={cell.booking ? 'calendar-booked' : row.room.isBlocked ? 'calendar-blocked' : 'calendar-open'}>{cell.booking ? 'Booked' : row.room.isBlocked ? 'Blocked' : 'Available'}</td>)}</tr>)}</tbody></table></div>}
      </section>

      <ConfirmModal open={!!confirm} title={confirm?.title} message={confirm?.message} confirmText={confirm?.confirmText || 'Confirm'} danger={confirm?.danger} onConfirm={confirmAction} onCancel={() => setConfirm(null)} />
    </div>
  );
}
