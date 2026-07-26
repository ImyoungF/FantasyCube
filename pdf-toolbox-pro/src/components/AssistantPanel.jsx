import { Bot, SendHorizontal, ShieldCheck, WandSparkles, X } from 'lucide-react';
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

const tutorialFor = tool => {
  if (!tool) return '';
  const steps = {
    merge: '1. 添加至少两个 PDF。2. 调整文件顺序。3. 检查无误后，由你点击“确认合并”。',
    compress: '1. 添加一个 PDF。2. 选择压缩模式。3. 由你点击“开始压缩”，完成后自行下载结果。',
    split: '1. 添加 PDF。2. 填写拆分方式或页码。3. 核对设置后，由你开始处理。',
    encrypt: '1. 添加 PDF。2. 设置并妥善保存密码。3. 由你确认加密；原文件不会被覆盖。',
    redact: '1. 添加 PDF。2. 标记需要涂抹的区域。3. 由你确认导出新的处理结果。',
    ocr: '1. 添加扫描件 PDF。2. 选择识别语言或参数。3. 由你开始识别并下载结果。',
    officeToPdf: '1. 添加 Office 文档。2. 确认已启用 LibreOffice。3. 由你点击转换并下载 PDF。',
  };
  return steps[tool.id] || `1. 在页面中添加需要处理的文件。2. 按页面提示完成参数设置。3. 检查无误后，由你点击执行并下载结果。`;
};

const presetFor = (content, tool) => {
  if (!tool?.p?.length) return {};
  const values = {};
  if (tool.p.some(parameter => parameter.n === 'angle')) {
    const angle = content.match(/(90|180|270)\s*(?:度|°)?/);
    if (angle) values.angle = angle[1];
  }
  if (tool.p.some(parameter => parameter.n === 'pageNumbers')) {
    const pages = content.match(/(?:第|页码|页面)?\s*([0-9][0-9,，\-—至到\s]*)\s*页?/);
    if (pages) values.pageNumbers = pages[1].replace(/[，\s]/g, ',').replace(/[至到—]/g, '-').replace(/,+/g, ',');
  }
  return values;
};

const presetDescription = values => Object.entries(values).map(([name, value]) => ({ angle: `角度 ${value}°`, pageNumbers: `页码 ${value}` }[name] || `${name} ${value}`)).join('、');

export default function AssistantPanel({ visible, onClose, currentTool, tools = [], onSelectTool }) {
  const [messages, setMessages] = useState([{ role: 'assistant', content: WELCOME }]);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [suggestedTool, setSuggestedTool] = useState(null);
  const listRef = useRef(null);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages, visible]);

  const addControlMessage = content => setMessages(previous => [...previous, { role: 'assistant', content }]);

  const handleDialogueControl = content => {
    const command = content.trim();
    const tool = suggestTool(command, tools) || currentTool;
    const preset = presetFor(command, tool);
    if (tool && (suggestTool(command, tools) || Object.keys(preset).length)) {
      onSelectTool?.(tool, Object.keys(preset).length ? preset : null);
      setSuggestedTool(tool);
      const presetCopy = Object.keys(preset).length ? `已预填 ${presetDescription(preset)}；请在页面中检查。` : '';
      addControlMessage(`已打开「${tool.name}」。${presetCopy} 操作教程：${tutorialFor(tool)}`);
    } else if (/(上传|选择|确认|执行|处理|下载)/.test(command)) {
      addControlMessage(`我会继续指导你操作，但不会替你选择文件、提交处理或下载结果。当前工具教程：${tutorialFor(currentTool)}`);
    }
  };

  const send = async () => {
    const content = text.trim();
    if (!content || sending) return;
    const nextMessages = [...messages, { role: 'user', content }];
    setMessages(nextMessages);
    setSuggestedTool(suggestTool(content, tools));
    handleDialogueControl(content);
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
        </div>
        <p><ShieldCheck size={13} />方方负责打开工具页和讲解步骤；文件、参数、处理与下载均由你亲自操作。</p>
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
