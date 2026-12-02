import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <nav className="navbar">
      <Link to="/" className="brand">StayEasy</Link>
      <div className="nav-links">
        <Link to="/">Search</Link>
        {user?.role === 'customer' && <Link to="/my-bookings">My Bookings</Link>}
        {user && <Link to="/assistant">AI Assistant</Link>}
        {user && (user.role === 'staff' || user.role === 'admin') && (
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
