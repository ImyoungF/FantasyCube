import { useEffect, useState } from 'react';
import { KeyRound, LoaderCircle, ShieldCheck } from 'lucide-react';

import {
  AUTH_REQUIRED_EVENT,
  authenticateApiToken,
  clearApiToken,
  probeAuthentication,
} from '../utils/apiFetch';

export default function AuthGate({ children }) {
  const [checking, setChecking] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    probeAuthentication()
      .then(result => {
        if (cancelled) return;
        setAuthenticated(result);
        setError('');
      })
      .catch(() => {
        if (cancelled) return;
        setError('无法连接 FantasyCube 服务，请确认容器或服务器已启动。');
        setAuthenticated(false);
      })
      .finally(() => {
        if (!cancelled) setChecking(false);
      });

    const onRequired = () => {
      clearApiToken();
      setAuthenticated(false);
      setChecking(false);
      setError('会话未认证或令牌已失效，请重新输入。');
    };
    window.addEventListener(AUTH_REQUIRED_EVENT, onRequired);
    return () => {
      cancelled = true;
      window.removeEventListener(AUTH_REQUIRED_EVENT, onRequired);
    };
  }, []);

  const submit = async event => {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      await authenticateApiToken(token);
      setToken('');
      setAuthenticated(true);
    } catch (submitError) {
      setError(submitError.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (checking) {
    return (
      <div className="auth-gate auth-gate--loading">
        <LoaderCircle className="spin" size={28} />
        <span>正在检查 FantasyCube 服务…</span>
      </div>
    );
  }

  if (!authenticated) {
    return (
      <div className="auth-gate">
        <form className="auth-gate__card" onSubmit={submit}>
          <span className="auth-gate__icon"><KeyRound size={26} /></span>
          <h1>输入 FantasyCube 访问令牌</h1>
          <p>服务器已启用 API 认证。令牌只保存在当前浏览器标签页的会话存储中，关闭标签页后自动清除。</p>
          <label>
            <span>Bearer Token</span>
            <input
              autoFocus
              type="password"
              autoComplete="current-password"
              minLength={24}
              value={token}
              onChange={event => setToken(event.target.value)}
              placeholder="至少 24 个字符"
            />
          </label>
          {error && <div className="auth-gate__error">{error}</div>}
          <button type="submit" disabled={submitting || token.trim().length < 24}>
            {submitting ? <LoaderCircle className="spin" size={16} /> : <ShieldCheck size={16} />}
            验证并进入
          </button>
        </form>
      </div>
    );
  }

  return children;
}
