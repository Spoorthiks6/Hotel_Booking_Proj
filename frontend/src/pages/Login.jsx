import { useState } from 'react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

function getReturnPath(location) {
  return location.state?.from || sessionStorage.getItem('returnAfterAuth') || '';
}

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    const result = await login(email, password);
    if (result.success) {
      const returnPath = getReturnPath(location);
      sessionStorage.removeItem('returnAfterAuth');
      navigate(returnPath || (result.user?.role === 'staff' || result.user?.role === 'admin' ? '/staff' : '/'), { replace: true });
    } else {
      setError(result.message);
    }
  }

  return (
    <div className="form-page auth-page">
      <div className="auth-brand">StayEasy</div>
      <h2>Welcome back</h2>
      <p className="muted">Sign in to continue your booking journey.</p>
      {error && <p className="error">{error}</p>}
      <form onSubmit={handleSubmit}>
        <label>Email<input placeholder="you@example.com" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label>Password<input placeholder="Your password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
        <button className="btn" type="submit">Sign in</button>
      </form>
      <p>No account? <Link to="/register" state={{ from: getReturnPath(location) }}>Create one</Link></p>
      <p className="muted auth-demo">Demo accounts are available after running the seed script.</p>
    </div>
  );
}
