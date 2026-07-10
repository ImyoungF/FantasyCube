import { apiFetch } from '../utils/apiFetch';
import { useState, useEffect, useRef } from 'react';

export default function MessagePanel({ visible, onClose }) {
  const [messages, setMessages] = useState([]);
  const [nickname, setNickname] = useState('');
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [deleting, setDeleting] = useState(null);
  const [error, setError] = useState(null);
  const listRef = useRef(null);
  const pollRef = useRef(null);

  const fetchMessages = async () => {
    try {
      const r = await apiFetch('/api/messages');
      if (r.ok) {
        const data = await r.json();
        setMessages(data);
      }
    } catch { /* ignore */ }
  };

  const deleteMessage = async (msgId) => {
    if (!confirm("确定要删除这条留言吗？")) return;
    setDeleting(msgId);
    try {
      const r = await apiFetch("/api/messages/" + msgId, { method: "DELETE" });
      if (r.ok) {
        setMessages((prev) => prev.filter((m) => m.id !== msgId));
      }
    } catch { /* ignore */ }
    finally { setDeleting(null); }
  };

  useEffect(() => {
    const initial = window.setTimeout(fetchMessages, 0);
    pollRef.current = window.setInterval(fetchMessages, 5000);
    return () => {
      window.clearTimeout(initial);
      window.clearInterval(pollRef.current);
    };
  }, []);

  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [messages]);

  const send = async () => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setSending(true); setError(null);
    try {
      const r = await apiFetch('/api/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nickname: nickname.trim() || '匿名', content: trimmed }),
      });
      if (r.ok) {
        setText('');
        await fetchMessages();
      } else {
        const d = await r.json();
        setError(d.error || '发送失败');
      }
    } catch {
      setError('网络错误');
    } finally {
      setSending(false);
    }
  };

  const handleKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  if (!visible) return null;

  return (
    <div style={{
      width: 280, flexShrink: 0,
      display: 'flex', flexDirection: 'column',
      background: 'var(--glass-bg)',
      backdropFilter: 'saturate(180%) blur(24px)',
      WebkitBackdropFilter: 'saturate(180%) blur(24px)',
      borderLeft: '1px solid var(--glass-border)',
      overflow: 'hidden',
      animation: 'slideLeft 0.3s var(--ease-out)',
    }}>
      {/* Header */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '16px 16px 10px',
        borderBottom: '1px solid var(--hairline)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--ink-60)" strokeWidth="1.5" strokeLinecap="round">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
          </svg>
          <span style={{ fontFamily: 'var(--font-text)', fontSize: 13, fontWeight: 600, color: 'var(--ink)' }}>
            留言板
          </span>
        </div>
        <button onClick={onClose} style={{
          border: 'none', background: 'none', cursor: 'pointer',
          color: 'var(--ink-40)', fontSize: 16, padding: '2px 4px',
          fontFamily: 'var(--font-text)',
        }}>×</button>
      </div>

      {/* Message list */}
      <div ref={listRef} style={{
        flex: 1, overflow: 'auto', padding: '12px 14px',
        display: 'flex', flexDirection: 'column', gap: 10,
      }}>
        {messages.length === 0 && (
          <div style={{
            textAlign: 'center', color: 'var(--ink-40)', fontSize: 12,
            padding: '40px 0', fontFamily: 'var(--font-text)',
          }}>
            暂无留言，来说两句吧
          </div>
        )}
        {messages.map(m => (
          <div key={m.id} style={{
            padding: '10px 12px',
            background: 'rgba(0,0,0,0.02)',
            borderRadius: 10,
            border: '1px solid var(--hairline)',
          }}>
            <div style={{
              display: 'flex', justifyContent: 'space-between',
              marginBottom: 4,
            }}>
              <span style={{
                fontFamily: 'var(--font-text)', fontSize: 11, fontWeight: 600,
                color: 'var(--blue)',
              }}>{m.nickname}</span>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <span style={{
                  fontFamily: "var(--font-text)", fontSize: 10, color: "var(--ink-40)",
                }}>{m.created_at ? new Date(m.created_at + "Z").toLocaleString("zh-CN", {month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"}) : ""}</span>
                <button
                  onClick={() => deleteMessage(m.id)}
                  disabled={deleting === m.id}
                  title="删除留言"
                  style={{
                    border: "none", background: "none", cursor: "pointer",
                    color: "var(--ink-30)", fontSize: 12, padding: "1px 3px",
                    fontFamily: "var(--font-text)", lineHeight: 1,
                    opacity: deleting === m.id ? 0.4 : 0.6,
                    transition: "opacity 0.15s",
                  }}
                  onMouseEnter={(e) => { e.target.style.opacity = "1"; }}
                  onMouseLeave={(e) => { e.target.style.opacity = deleting === m.id ? "0.4" : "0.6"; }}
                >{deleting === m.id ? "..." : "🗑"}</button>
              </div>
            </div>
            <div style={{
              fontFamily: 'var(--font-text)', fontSize: 12,
              color: 'var(--ink)', lineHeight: 1.5, wordBreak: 'break-word',
            }}>{m.content}</div>
          </div>
        ))}
      </div>

      {/* Input area */}
      <div style={{
        padding: '10px 14px 14px',
        borderTop: '1px solid var(--hairline)',
      }}>
        {error && (
          <div style={{
            fontFamily: 'var(--font-text)', fontSize: 11, color: 'var(--red)',
            marginBottom: 6,
          }}>{error}</div>
        )}
        <input
          value={nickname}
          onChange={e => setNickname(e.target.value)}
          placeholder="昵称（选填）"
          maxLength={20}
          style={{
            width: '100%', padding: '6px 10px', marginBottom: 8,
            border: '1px solid var(--hairline)', borderRadius: 7,
            fontFamily: 'var(--font-text)', fontSize: 12,
            color: 'var(--ink)', outline: 'none',
            background: 'var(--canvas)',
            transition: 'border 0.2s',
          }}
          onFocus={e => e.target.style.borderColor = 'var(--blue)'}
          onBlur={e => e.target.style.borderColor = 'var(--hairline)'}
        />
        <div style={{ display: 'flex', gap: 8 }}>
          <textarea
            value={text}
            onChange={e => setText(e.target.value)}
            onKeyDown={handleKey}
            placeholder="输入留言…"
            maxLength={1000}
            rows={2}
            style={{
              flex: 1, padding: '8px 10px',
              border: '1px solid var(--hairline)', borderRadius: 7,
              fontFamily: 'var(--font-text)', fontSize: 12,
              color: 'var(--ink)', outline: 'none',
              background: 'var(--canvas)',
              resize: 'none',
              transition: 'border 0.2s',
            }}
            onFocus={e => e.target.style.borderColor = 'var(--blue)'}
            onBlur={e => e.target.style.borderColor = 'var(--hairline)'}
          />
          <button onClick={send} disabled={sending || !text.trim()} style={{
            padding: '8px 14px',
            background: sending || !text.trim()
              ? 'var(--hairline)'
              : 'linear-gradient(135deg, var(--blue), #2d8cf0)',
            color: sending || !text.trim() ? 'var(--ink-40)' : '#fff',
            border: 'none', borderRadius: 7,
            fontFamily: 'var(--font-text)', fontSize: 12, fontWeight: 500,
            cursor: sending || !text.trim() ? 'default' : 'pointer',
            whiteSpace: 'nowrap',
            transition: 'all 0.2s',
          }}>
            {sending ? '…' : '发送'}
          </button>
        </div>
      </div>
    </div>
  );
}
