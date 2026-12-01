import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import API from '../api/axios';
import HotelCard from '../components/HotelCard';

function todayString() {
  const d = new Date();
  const offset = d.getTimezoneOffset();
  const local = new Date(d.getTime() - offset * 60 * 1000);
  return local.toISOString().slice(0, 10);
}

export default function Search() {
  const [hotels, setHotels] = useState([]);
  const [city, setCity] = useState('');
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [checkIn, setCheckIn] = useState('');
  const [checkOut, setCheckOut] = useState('');
  const [error, setError] = useState('');
  const today = todayString();

  const fetchHotels = async () => {
    try {
      setError('');
      if ((checkIn && checkIn < today) || (checkOut && checkOut < today)) {
        setError('Check-in and check-out dates cannot be before today.');
        setHotels([]);
        return;
      }
      if (checkIn && checkOut && checkOut <= checkIn) {
        setError('Check-out must be after check-in.');
        setHotels([]);
        return;
      }

      const params = {};
      if (city) params.city = city;
      if (minPrice) params.minPrice = minPrice;
      if (maxPrice) params.maxPrice = maxPrice;
      if (checkIn) params.checkIn = checkIn;
      if (checkOut) params.checkOut = checkOut;

      const res = await API.get('/hotels', { params });
      const data = Array.isArray(res.data) ? res.data : (res.data.hotels || []);
      setHotels(data);
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to fetch hotels');
      setHotels([]);
    }
  };

  useEffect(() => {
    fetchHotels();
  }, []);

  const handleSearch = (e) => {
    e.preventDefault();
    fetchHotels();
  };

  return (
    <div className="container">
      <div className="hero-section search-hero">
        <div className="search-hero-copy"><span className="search-hero-eyebrow">StayEasy · Hotels & stays</span><h2>Find your stay</h2></div>
        <form className="search-bar" onSubmit={handleSearch}>
          <label>
            City
            <input type="text" placeholder="e.g. Bengaluru" value={city} onChange={(e) => setCity(e.target.value)} />
          </label>
          <label>
            Min price
            <input type="number" placeholder="Min price" value={minPrice} onChange={(e) => setMinPrice(e.target.value)} />
          </label>
          <label>
            Max price
            <input type="number" placeholder="Max price" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} />
          </label>
          <label>
            Check-in
            <input type="date" min={today} value={checkIn} onChange={(e) => {
              const value = e.target.value;
              setCheckIn(value);
              if (checkOut && value >= checkOut) setCheckOut('');
            }} />
          </label>
          <label>
            Check-out
            <input type="date" min={checkIn ? checkIn : today} value={checkOut} onChange={(e) => setCheckOut(e.target.value)} />
          </label>
          <button type="submit" className="btn">Search</button>
        </form>
      </div>

      {error && <p className="error">{error}</p>}

      <div className="grid">
        {Array.isArray(hotels) && hotels.length > 0 ? (
          hotels.map((hotel) => (
            <HotelCard key={hotel._id} hotel={hotel} checkIn={checkIn} checkOut={checkOut} />
          ))
        ) : (
          !error && <p className="muted">No hotels found matching your criteria.</p>
        )}
      </div>
    </div>
  );
}
