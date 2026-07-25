import { Bot, SendHorizontal, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../utils/apiFetch';

const WELCOME = '你好呀，我是方方。无论是合并、压缩还是整理 PDF，都可以告诉我；我会帮你选个省事的做法，再陪你一步步完成。';
const toPlainAssistantText = content => String(content || '').replaceAll('*', '');

export default function AssistantPanel({ visible, onClose, currentTool }) {
  const [messages, setMessages] = useState([{ role: 'assistant', content: WELCOME }]);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const listRef = useRef(null);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages, visible]);

  const send = async () => {
    const content = text.trim();
    if (!content || sending) return;
    const nextMessages = [...messages, { role: 'user', content }];
    setMessages(nextMessages);
    setText('');
    setSending(true);
    setError('');
    try {
      const response = await apiFetch('/api/v1/assistant/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: nextMessages.slice(-12),
          current_tool: currentTool?.name || '',
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || 'AI 助手暂时不可用');
      setMessages(previous => [...previous, { role: 'assistant', content: toPlainAssistantText(data.reply) }]);
    } catch (requestError) {
      setError(requestError.message || '网络错误，请稍后重试');
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = event => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  };

  if (!visible) return null;

  return (
    <aside className="assistant-panel" aria-label="AI 助手">
      <header className="assistant-panel__header">
        <div><Bot size={17} /><span>方方 · AI 助手</span></div>
        <button onClick={onClose} aria-label="关闭 AI 助手"><X size={17} /></button>
      </header>
      <p className="assistant-panel__notice">仅发送聊天文字与当前工具名称，请勿粘贴敏感信息或完整 PDF 内容。</p>
      <div className="assistant-panel__messages" ref={listRef}>
        {messages.map((message, index) => (
          <div className={`assistant-message is-${message.role}`} key={`${message.role}-${index}`}>
            {message.content}
          </div>
        ))}
        {sending && <div className="assistant-message is-assistant">正在思考…</div>}
      </div>
      <div className="assistant-panel__composer">
        {error && <p className="assistant-panel__error">{error}</p>}
        <textarea value={text} onChange={event => setText(event.target.value)} onKeyDown={handleKeyDown}
          placeholder="例如：如何压缩 PDF 但保证清晰？" maxLength={2000} rows={3} />
        <button onClick={send} disabled={sending || !text.trim()}><SendHorizontal size={15} />发送</button>
      </div>
    </aside>
  );
}
