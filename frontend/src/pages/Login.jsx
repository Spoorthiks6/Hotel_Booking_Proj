import { useState } from 'react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import GoogleAuthButton from '../components/GoogleAuthButton';

const googleAuthErrors = {
  not_configured: 'Google sign-in is not configured on this server.',
  provider_failed: 'Google sign-in could not be completed. Please try again.',
  invalid_profile: 'Google did not return a verified email address.',
  account_conflict: 'This email is linked to another Google account. Sign in with the existing method.',
  account_inactive: 'This account has been deactivated. Contact an administrator.',
  session_invalid: 'Google sign-in could not establish your session. Please try again.',
};

function getReturnPath(location) {
  return location.state?.from || sessionStorage.getItem('returnAfterAuth') || '';
}

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const navigate = useNavigate();
  const location = useLocation();
  const oauthError = new URLSearchParams(location.search).get('oauth_error');
  const [error, setError] = useState(googleAuthErrors[oauthError] || '');
  const { login } = useAuth();

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    const result = await login(email, password);
    if (result.success) {
      const returnPath = getReturnPath(location);
      sessionStorage.removeItem('returnAfterAuth');
      const defaultPath = ['admin', 'head_admin'].includes(result.user?.role)
        ? '/staff/access'
        : (result.user?.role === 'staff' ? '/staff' : '/');
      navigate(returnPath || defaultPath, { replace: true });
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
      <GoogleAuthButton returnPath={getReturnPath(location)} />
      <p>No account? <Link to="/register" state={{ from: getReturnPath(location) }}>Create one</Link></p>
    </div>
  );
}
