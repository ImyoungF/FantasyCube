import { Bot, FolderSearch, SendHorizontal, ShieldCheck, WandSparkles, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../utils/apiFetch';

const WELCOME = '你好呀，我是方方。无论是合并、压缩还是整理 PDF，都可以告诉我；我会帮你选个省事的做法，再陪你一步步完成。';
const toPlainAssistantText = content => String(content || '').replaceAll('*', '');

const TOOL_INTENTS = [
  { pattern: /压缩|变小|减小.*体积/, id: 'compress' },
  { pattern: /合并|拼接/, id: 'merge' },
  { pattern: /拆分|分割/, id: 'split' },
  { pattern: /旋转/, id: 'rotate' },
  { pattern: /裁剪/, id: 'crop' },
  { pattern: /水印/, id: 'watermark' },
  { pattern: /页码/, id: 'addPageNumbers' },
  { pattern: /加密|密码保护/, id: 'encrypt' },
  { pattern: /涂抹|脱敏/, id: 'redact' },
  { pattern: /隐私|元数据/, id: 'privacyClean' },
  { pattern: /ocr|识别文字|扫描件/, id: 'ocr' },
  { pattern: /word/, id: 'pdfToWord' },
  { pattern: /excel/, id: 'pdfToExcel' },
  { pattern: /长图|图片/, id: 'pdfToImages' },
  { pattern: /书签|目录/, id: 'bookmarks' },
];

const suggestTool = (content, tools) => {
  const match = TOOL_INTENTS.find(intent => intent.pattern.test(content.toLowerCase()));
  return match ? tools.find(tool => tool.id === match.id) || null : null;
};

export default function AssistantPanel({ visible, onClose, currentTool, tools = [], onSelectTool, onFocusUpload }) {
  const [messages, setMessages] = useState([{ role: 'assistant', content: WELCOME }]);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [suggestedTool, setSuggestedTool] = useState(null);
  const listRef = useRef(null);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages, visible]);

  const send = async () => {
    const content = text.trim();
    if (!content || sending) return;
    const nextMessages = [...messages, { role: 'user', content }];
    setMessages(nextMessages);
    setSuggestedTool(suggestTool(content, tools));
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

  const goToTool = tool => {
    if (!tool || !onSelectTool) return;
    onSelectTool(tool);
  };

  return (
    <aside className="assistant-panel" aria-label="AI 助手">
      <header className="assistant-panel__header">
        <div><Bot size={17} /><span>方方 · AI 助手</span></div>
        <button onClick={onClose} aria-label="关闭 AI 助手"><X size={17} /></button>
      </header>
      <p className="assistant-panel__notice">仅发送聊天文字与当前工具名称，请勿粘贴敏感信息或完整 PDF 内容。</p>
      <section className="assistant-panel__controls" aria-label="方方协助操作">
        <div className="assistant-panel__controls-title"><WandSparkles size={14} /><span>方方协助操作</span></div>
        <div className="assistant-panel__control-row">
          <select value={currentTool?.id || ''} onChange={event => goToTool(tools.find(tool => tool.id === event.target.value))} aria-label="选择要前往的工具">
            {tools.map(tool => <option key={tool.id} value={tool.id}>{tool.name}</option>)}
          </select>
          <button type="button" onClick={onFocusUpload}><FolderSearch size={14} />定位上传区</button>
        </div>
        <p><ShieldCheck size={13} />只协助导航；选择文件、开始处理和下载结果始终由你确认。</p>
      </section>
      {suggestedTool && suggestedTool.id !== currentTool?.id && (
        <div className="assistant-panel__suggestion">
          <span>我建议使用「{suggestedTool.name}」</span>
          <button type="button" onClick={() => goToTool(suggestedTool)}>前往工具</button>
        </div>
      )}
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
