import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children, roles }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) {
    const returnPath = `${location.pathname}${location.search}`;
    sessionStorage.setItem('returnAfterAuth', returnPath);
    return <Navigate to="/login" state={{ from: returnPath }} replace />;
  }
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return children;
}
