import { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

function getSafeReturnPath(path) {
  if (!path || !path.startsWith('/') || path.startsWith('//')) return '';
  try {
    const target = new URL(path, window.location.origin);
    return target.origin === window.location.origin
      ? `${target.pathname}${target.search}${target.hash}`
      : '';
  } catch {
    return '';
  }
}

export default function OAuthCallback() {
  const { completeOAuthLogin } = useAuth();
  const navigate = useNavigate();
  const callbackStarted = useRef(false);

  useEffect(() => {
    if (callbackStarted.current) return;
    callbackStarted.current = true;

    const fragment = new URLSearchParams(window.location.hash.slice(1));
    const token = fragment.get('access_token');
    const oauthError = fragment.get('oauth_error');
    window.history.replaceState(
      window.history.state,
      document.title,
      `${window.location.pathname}${window.location.search}`,
    );

    if (!token) {
      const error = oauthError || 'invalid_profile';
      navigate(`/login?oauth_error=${encodeURIComponent(error)}`, { replace: true });
      return;
    }

    completeOAuthLogin(token)
      .then((user) => {
        const returnPath = getSafeReturnPath(sessionStorage.getItem('returnAfterAuth'));
        sessionStorage.removeItem('returnAfterAuth');
        const defaultPath = ['admin', 'head_admin'].includes(user.role)
          ? '/staff/access'
          : (user.role === 'staff' ? '/staff' : '/');
        navigate(
          returnPath || defaultPath,
          { replace: true },
        );
      })
      .catch(() => {
        sessionStorage.removeItem('returnAfterAuth');
        navigate('/login?oauth_error=session_invalid', { replace: true });
      });
  }, [completeOAuthLogin, navigate]);

  return <p className="muted">Completing Google sign-in…</p>;
}
