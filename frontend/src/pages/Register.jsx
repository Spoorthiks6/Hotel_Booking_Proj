import { useState } from 'react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import GoogleAuthButton from '../components/GoogleAuthButton';

function getReturnPath(location) {
  return location.state?.from || sessionStorage.getItem('returnAfterAuth') || '';
}

export default function Register() {
  const [form, setForm] = useState({ name: '', email: '', password: '' });
  const [error, setError] = useState('');
  const { register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  function update(field) { return (e) => setForm({ ...form, [field]: e.target.value }); }

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    try {
      const result = await register(form.name, form.email, form.password);
      const returnPath = getReturnPath(location);
      sessionStorage.removeItem('returnAfterAuth');
      navigate(returnPath || '/', { replace: true });
    } catch (err) {
      setError(err.response?.data?.detail || err.response?.data?.message || 'Registration failed');
    }
  }

  return (
    <div className="form-page auth-page">
      <div className="auth-brand">StayEasy</div>
      <h2>Create your account</h2>
      <p className="muted">Create a customer account to save your stay details and manage bookings.</p>
      {error && <p className="error">{error}</p>}
      <form onSubmit={handleSubmit}>
        <label>Full name<input placeholder="Full name" value={form.name} onChange={update('name')} required /></label>
        <label>Email<input placeholder="you@example.com" type="email" value={form.email} onChange={update('email')} required /></label>
        <label>Password<input placeholder="At least 6 characters" type="password" value={form.password} onChange={update('password')} required /></label>
        <button className="btn" type="submit">Create account</button>
      </form>
      <GoogleAuthButton returnPath={getReturnPath(location)} />
      <p className="muted">Staff accounts are created and assigned hotels by an administrator.</p>
      <p>Already have an account? <Link to="/login" state={{ from: getReturnPath(location) }}>Sign in</Link></p>
    </div>
  );
}
