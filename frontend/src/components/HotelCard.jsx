import { Link } from 'react-router-dom';

export default function HotelCard({ hotel, checkIn = '', checkOut = '' }) {
  const hotelImage = hotel.imageUrls?.[0] || hotel.images?.[0] || 'https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=800&q=80';
  const query = new URLSearchParams();
  if (checkIn) query.set('checkIn', checkIn);
  if (checkOut) query.set('checkOut', checkOut);
  const queryString = query.toString();

  return (
    <div className="card hotel-card">
      <img src={hotelImage} alt={hotel.name} className="hotel-image" />
      <div className="card-body">
        <h3>{hotel.name}</h3>
        <p className="muted">{hotel.location?.city}, {hotel.location?.country}</p>
        <p>{hotel.description}</p>
        <div className="row">
          <span className="badge">
            {hotel.avgRating > 0 ? `⭐ ${hotel.avgRating.toFixed(1)}` : '⭐ New'}
            {hotel.reviewCount ? ` (${hotel.reviewCount})` : ''}
          </span>
          <span className="badge">{hotel.availableRooms ?? hotel.totalRooms ?? 4} rooms available</span>
        </div>
        <Link className="btn" to={`/hotels/${hotel._id}${queryString ? `?${queryString}` : ''}`}>
          View & Book
        </Link>
      </div>
    </div>
  );
}
