import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Navbar() {
  const { user, logout, hotels, hotelsLoading, hotelsError, selectHotel } = useAuth();
  const navigate = useNavigate();
  const canManageHotels = ['staff', 'admin', 'head_admin'].includes(user?.role);
  const canManageStaff = ['admin', 'head_admin'].includes(user?.role);

  return (
    <nav className="navbar">
      <Link to="/" className="brand">StayEasy</Link>
      <div className="nav-links">
        <Link to="/">Search</Link>
        {user?.role === 'customer' && <Link to="/my-bookings">My Bookings</Link>}
        {user && <Link to="/assistant">AI Assistant</Link>}
        {user && canManageHotels && (
          <>
            <Link to="/staff">Staff Dashboard</Link>
            <Link to="/staff/bookings">Manage Bookings</Link>
            <Link to="/staff/ml-predictions">ML Predictions</Link>
            <Link to="/staff/pricing-suggestions">Pricing AI</Link>
            <Link to="/staff/guest-segments">Segments</Link>
            <Link to="/staff/ai-reports">AI Reports</Link>
            <Link to="/staff/upload-dataset">Upload Dataset</Link>
            <Link to="/staff/reports">Reports</Link>
          </>
        )}
        {canManageStaff && <Link to="/staff/access">Staff Access</Link>}
        {canManageHotels && hotelsLoading && <span className="nav-hotel-status">Loading hotels…</span>}
        {canManageHotels && !hotelsLoading && hotelsError && (
          <span className="nav-hotel-status error" role="alert">{hotelsError}</span>
        )}
        {canManageHotels && !hotelsLoading && !hotelsError && hotels.length > 0 && (
          <label className="hotel-selector">
            <span className="sr-only">Select active hotel</span>
            <select
              aria-label="Select active hotel"
              value={user.hotel || ''}
              onChange={(event) => selectHotel(event.target.value)}
            >
              {hotels.map((hotel) => (
                <option key={hotel._id} value={hotel._id}>
                  {hotel.name}{hotel.location?.city ? ` — ${hotel.location.city}` : ''}
                </option>
              ))}
            </select>
          </label>
        )}
        {canManageHotels && !hotelsLoading && !hotelsError && hotels.length === 0 && (
          <Link to="/staff">Set up hotel</Link>
        )}
        {!user && <Link to="/login">Login</Link>}
        {!user && <Link to="/register">Register</Link>}
        {user && (
          <button
            className="link-btn"
            onClick={() => {
              logout();
              navigate('/');
            }}
          >
            Logout ({user.name})
          </button>
        )}
      </div>
    </nav>
  );
}
