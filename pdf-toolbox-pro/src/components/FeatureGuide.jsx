import { useEffect } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  CircleHelp,
  Download,
  FileStack,
  Gauge,
  Layers3,
  ListChecks,
  MousePointerClick,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Workflow,
  X,
} from 'lucide-react';

const GUIDES = {
  workflow: {
    eyebrow: 'PIPELINE GUIDE',
    title: '用一条流水线处理整批 PDF',
    summary: '把重复操作排成步骤链，多个文件只需配置一次。每个文件会按相同步骤依次处理，最后统一打包下载。',
    accent: 'blue',
    icon: Workflow,
    steps: [
      { icon: FileStack, title: '加入文件', text: '一次选择多个 PDF，也可以稍后继续追加。原文件不会被覆盖。' },
      { icon: Layers3, title: '搭建步骤链', text: '从左侧添加旋转、水印、隐私清理或压缩，并拖动调整执行顺序。' },
      { icon: Play, title: '后台运行', text: '点击运行后即可离开页面；任务中心会持续显示每个阶段的进度。' },
      { icon: Download, title: '下载结果包', text: '完成后下载 ZIP，其中包含处理后的 PDF 与 workflow-report.json 报告。' },
    ],
    tips: [
      '先做隐私清理，再添加水印和页码，可避免旧批注或脚本残留。',
      '压缩通常放在最后一步，避免后续编辑再次放大文件。',
      '大量文件建议先用 1 个样本验证步骤顺序，再运行整批任务。',
    ],
  },
  tasks: {
    eyebrow: 'TASK CENTER GUIDE',
    title: '任务中心是所有后台处理的控制台',
    summary: 'OCR、压缩、工作流和格式转换都在隔离进程中执行。关闭工具页不会终止任务，结果会在服务器临时保留，并按隐私策略自动过期。',
    accent: 'blue',
    icon: ListChecks,
    steps: [
      { icon: Gauge, title: '查看进度', text: '状态卡显示等待、处理中、完成或失败；进度和阶段说明会自动刷新。' },
      { icon: MousePointerClick, title: '随时取消', text: '运行中的任务可取消，工作进程会停止，未完成的临时结果会被清理。' },
      { icon: RefreshCw, title: '失败后重试', text: '重试会复用原始输入和参数，生成新的任务记录，不会覆盖旧记录。' },
      { icon: Download, title: '下载与清理', text: '完成后下载结果；不再需要时可以删除记录和当前会话的临时文件。' },
    ],
    tips: [
      '“等待中”表示并发工作进程已满，系统会自动启动，无需重复提交。',
      '结果默认会自动过期；重要文件请完成后及时下载。',
      '压缩任务会在多个候选结果中自动选择通过清晰度校验且体积最小的一份。',
    ],
  },
};

export function GuideButton({ onClick, label = '使用教程' }) {
  return (
    <button className="fc-button fc-button--quiet guide-button" onClick={onClick}>
      <CircleHelp size={14} /> {label}
    </button>
  );
}

export function GuideBanner({ type, onOpen }) {
  const guide = GUIDES[type];
  if (!guide) return null;
  const Icon = guide.icon;
  return (
    <section className={`guide-banner is-${guide.accent}`}>
      <span className="guide-banner__icon"><Icon size={20} /></span>
      <div>
        <strong>{guide.title}</strong>
        <small>{guide.summary}</small>
      </div>
      <button onClick={onOpen}>查看 4 步教程 <ArrowRight size={14} /></button>
    </section>
  );
}

export default function FeatureGuide({ type, open, onClose }) {
  const guide = GUIDES[type];
  useEffect(() => {
    if (!open) return undefined;
    const onKey = event => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  if (!open || !guide) return null;
  const Icon = guide.icon;
  return (
    <div className="guide-overlay" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
      <section className={`guide-dialog is-${guide.accent}`} role="dialog" aria-modal="true" aria-labelledby={`guide-${type}-title`}>
        <header>
          <span className="guide-dialog__mark"><Icon size={24} /></span>
          <div>
            <span className="section-eyebrow">{guide.eyebrow}</span>
            <h2 id={`guide-${type}-title`}>{guide.title}</h2>
            <p>{guide.summary}</p>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="关闭教程"><X size={18} /></button>
        </header>

        <div className="guide-dialog__steps">
          {guide.steps.map((step, index) => {
            const StepIcon = step.icon;
            return (
              <article key={step.title} style={{ '--guide-order': index }}>
                <span className="guide-step__number">{index + 1}</span>
                <span className="guide-step__icon"><StepIcon size={20} /></span>
                <div><strong>{step.title}</strong><p>{step.text}</p></div>
              </article>
            );
          })}
        </div>

        <aside className="guide-tips">
          <div><Sparkles size={17} /><strong>更顺手的小技巧</strong></div>
          <ul>{guide.tips.map(tip => <li key={tip}><CheckCircle2 size={14} /> <span>{tip}</span></li>)}</ul>
        </aside>

        <footer>
          <span><ShieldCheck size={14} /> 在线站点会上传服务器；任务按匿名会话隔离并自动过期</span>
          <button className="fc-button fc-button--primary" onClick={onClose}>知道了，开始使用</button>
        </footer>
      </section>
    </div>
  );
}
