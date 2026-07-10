const TOKEN_KEY = 'fantasycube:api-token';
const AUTH_REQUIRED_EVENT = 'fantasycube:auth-required';

export function getApiToken() {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

export function clearApiToken() {
  try {
    window.sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be disabled by browser policy. The current request still fails safely.
  }
}

function notifyAuthRequired() {
  window.dispatchEvent(new CustomEvent(AUTH_REQUIRED_EVENT));
}

export async function apiFetch(input, init = {}) {
  const headers = new Headers(init.headers || {});
  const token = getApiToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  const response = await window.fetch(input, {
    ...init,
    headers,
    credentials: 'same-origin',
  });
  if (response.status === 401) notifyAuthRequired();
  return response;
}

export async function probeAuthentication() {
  const response = await apiFetch('/api/v1/jobs/capabilities', { cache: 'no-store' });
  return response.status !== 401;
}

export async function authenticateApiToken(rawToken) {
  const token = String(rawToken || '').trim();
  if (token.length < 24) {
    throw new Error('访问令牌至少需要 24 个字符');
  }
  const response = await window.fetch('/api/v1/jobs/capabilities', {
    cache: 'no-store',
    credentials: 'same-origin',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || '访问令牌无效');
  }
  try {
    window.sessionStorage.setItem(TOKEN_KEY, token);
  } catch {
    throw new Error('浏览器禁止会话存储，无法安全保存访问令牌');
  }
  return true;
}

export { AUTH_REQUIRED_EVENT };
