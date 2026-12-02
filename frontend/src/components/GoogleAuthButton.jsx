import api from '../api/axios';

const authBaseUrl = (api.defaults.baseURL || window.location.origin).replace(/\/+$/, '');
const googleAuthUrl = new URL(`${authBaseUrl}/auth/google`, window.location.origin).toString();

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

export default function GoogleAuthButton({ returnPath }) {
  function rememberReturnPath() {
    const safePath = getSafeReturnPath(returnPath);
    if (safePath) sessionStorage.setItem('returnAfterAuth', safePath);
    else sessionStorage.removeItem('returnAfterAuth');
  }

  return (
    <>
      <div className="auth-divider"><span>or</span></div>
      <a className="btn google-auth-button" href={googleAuthUrl} onClick={rememberReturnPath}>
        Continue with Google
      </a>
    </>
  );
}
