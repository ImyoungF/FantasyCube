import { ToolIcon } from '../data/icons';
import { useCallback, useMemo, useRef, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { ArrowDown, ArrowLeft, ArrowUp, FileStack, GripVertical, Plus, Settings2, Sparkles, Trash2, UploadCloud, Workflow } from 'lucide-react';
import { createMultiJob } from '../utils/jobApi';
import { fmtSize } from '../utils/format';
import JobStatusPanel from './JobStatusPanel';
import FeatureGuide, { GuideBanner, GuideButton } from './FeatureGuide';

const STEP_LIBRARY = [
  { type: 'rotate', name: '旋转页面', desc: '批量旋转全部或指定页面', iconId: 'rotate', defaults: { angle: 90, pages: 'all' } },
  { type: 'remove_blanks', name: '删除空白页', desc: '保留文字、图片与矢量内容页', iconId: 'removeBlanks', defaults: {} },
  { type: 'watermark', name: '添加水印', desc: '叠加文字水印', iconId: 'watermark', defaults: { text: '机密文件', fontSize: 42, opacity: 0.22, color: '#64748b' } },
  { type: 'page_numbers', name: '添加页码', desc: '自动连续编号', iconId: 'addPageNumbers', defaults: { start: 1, fontSize: 11, position: 'bottom' } },
  { type: 'privacy_clean', name: '隐私清理', desc: '移除元数据、批注与脚本', iconId: 'privacyClean', defaults: { metadata: true, annotations: true, forms: true, attachments: true, javascript: true, layers: true } },
  { type: 'compress', name: '智能压缩', desc: '质量守门后自动选择最小结果', iconId: 'compress', defaults: { profile: 'smart', qualityFloor: 99.0 } },
];

function StepFields({ step, onChange }) {
  const value = step.params;
  const field = (key, next) => onChange({ ...step, params: { ...value, [key]: next } });
  if (step.type === 'rotate') return <div className="flow-fields"><label>角度<select value={value.angle} onChange={e => field('angle', Number(e.target.value))}><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label><label>页面范围<input value={value.pages} onChange={e => field('pages', e.target.value)} placeholder="all 或 1-3,8" /></label></div>;
  if (step.type === 'watermark') return <div className="flow-fields"><label>水印文字<input value={value.text} onChange={e => field('text', e.target.value)} /></label><label>字号<input type="number" min="12" max="120" value={value.fontSize} onChange={e => field('fontSize', Number(e.target.value))} /></label><label>透明度<input type="range" min="0.05" max="0.9" step="0.05" value={value.opacity} onChange={e => field('opacity', Number(e.target.value))} /><span>{Math.round(value.opacity * 100)}%</span></label><label>颜色<input type="color" value={value.color} onChange={e => field('color', e.target.value)} /></label></div>;
  if (step.type === 'page_numbers') return <div className="flow-fields"><label>起始编号<input type="number" value={value.start} onChange={e => field('start', Number(e.target.value))} /></label><label>位置<select value={value.position} onChange={e => field('position', e.target.value)}><option value="bottom">底部</option><option value="top">顶部</option></select></label><label>字号<input type="number" min="6" max="72" value={value.fontSize} onChange={e => field('fontSize', Number(e.target.value))} /></label></div>;
  if (step.type === 'privacy_clean') return <div className="flow-checks">{[['metadata','元数据'],['annotations','批注'],['links','链接'],['forms','表单'],['attachments','附件'],['javascript','脚本与动作'],['layers','隐藏图层']].map(([key,label]) => <label key={key}><input type="checkbox" checked={value[key] !== false} onChange={e => field(key, e.target.checked)} />{label}</label>)}</div>;
  if (step.type === 'compress') return <div className="flow-fields"><label>压缩策略<select value={value.profile || 'smart'} onChange={e => field('profile', e.target.value)}><option value="smart">智能推荐</option><option value="lossless">完全无损</option><option value="balanced">高清压缩</option><option value="strong">强力压缩</option></select></label>{value.profile !== 'lossless' && <label>最低清晰度<input type="range" min="94" max="99.8" step="0.1" value={value.qualityFloor ?? 99} onChange={e => field('qualityFloor', Number(e.target.value))} /><span>{Number(value.qualityFloor ?? 99).toFixed(1)}%</span></label>}</div>;
  return <p className="flow-no-options">此步骤无需额外参数。</p>;
}

export default function VisualBatchWorkflow({ onBack, onOpenTasks }) {
  const [files, setFiles] = useState([]);
  const [steps, setSteps] = useState([]);
  const [selected, setSelected] = useState(-1);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [guideOpen, setGuideOpen] = useState(false);
  const dragIndex = useRef(null);
  const onDrop = useCallback(accepted => { setFiles(current => [...current, ...accepted]); setJob(null); setError(''); }, []);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { 'application/pdf': ['.pdf'] } });

  const totalSize = useMemo(() => files.reduce((sum, file) => sum + file.size, 0), [files]);
  const makeStep = definition => ({
    id: crypto.randomUUID(),
    type: definition.type,
    name: definition.name,
    desc: definition.desc,
    iconId: definition.iconId,
    params: { ...definition.defaults },
  });
  const addStep = definition => {
    const next = makeStep(definition);
    setSteps(current => [...current, next]); setSelected(steps.length);
  };
  const loadExample = () => {
    const exampleTypes = ['privacy_clean', 'page_numbers', 'compress'];
    const example = exampleTypes
      .map(type => STEP_LIBRARY.find(item => item.type === type))
      .filter(Boolean)
      .map(makeStep);
    setSteps(example);
    setSelected(0);
  };
  const move = (from, to) => {
    if (to < 0 || to >= steps.length || from === to) return;
    setSteps(current => { const copy = [...current]; const [item] = copy.splice(from, 1); copy.splice(to, 0, item); return copy; });
    setSelected(to);
  };
  const submit = async () => {
    if (!files.length || !steps.length) return;
    setError('');
    try { setJob(await createMultiJob('workflow', files, { steps: steps.map(({ type, params }) => ({ type, params })) })); }
    catch (submitError) { setError(submitError.message); }
  };

  return <div className="visual-suite visual-workflow">
    <header className="workspace-topbar">
      <button className="icon-button" onClick={onBack}><ArrowLeft size={18} /></button><span className="workspace-topbar__icon"><ToolIcon id="batchWorkflow" size={22} strokeWidth="1.8" /></span>
      <div className="workspace-topbar__copy"><strong>批量工作流</strong><small>一条步骤链，同时处理多个 PDF</small></div>
      <span className="suite-counter"><FileStack size={14} /> {files.length} 个文件 · {steps.length} 个步骤</span>
      <GuideButton onClick={() => setGuideOpen(true)} />
      <button className="fc-button fc-button--primary" disabled={!files.length || !steps.length} onClick={submit}>运行工作流</button>
    </header>
    <GuideBanner type="workflow" onOpen={() => setGuideOpen(true)} />
    <div className="visual-suite__body three-pane">
      <aside className="suite-panel workflow-library">
        <div className="suite-panel__heading"><span><Plus size={15} /> 添加步骤</span><small>点击加入流水线</small></div>
        <div className="workflow-library__list">{STEP_LIBRARY.map(item => <button key={item.type} onClick={() => addStep(item)}><ToolIcon id={item.iconId || item.type} size={18} color="currentColor" /><span><strong>{item.name}</strong><small>{item.desc}</small></span><Plus size={14} /></button>)}</div>
        <div {...getRootProps()} className={`mini-dropzone ${isDragActive ? 'is-active' : ''}`}><input {...getInputProps()} /><UploadCloud size={20} /><strong>{isDragActive ? '松开添加 PDF' : '添加待处理 PDF'}</strong><small>支持多选与继续追加</small></div>
        {files.length > 0 && <div className="workflow-files"><header><span>{files.length} 个输入</span><button onClick={() => setFiles([])}>清空</button></header>{files.map((file,index) => <div key={`${file.name}-${index}`}><FileStack size={14} /><span><strong>{file.name}</strong><small>{fmtSize(file.size)}</small></span><button onClick={() => setFiles(current => current.filter((_,i) => i !== index))}><Trash2 size={13} /></button></div>)}<footer>合计 {fmtSize(totalSize)}</footer></div>}
      </aside>
      <main className="workflow-canvas">
        <div className="workflow-canvas__head"><div><span className="section-eyebrow">PIPELINE</span><h2>处理步骤</h2></div><span>从上到下执行</span></div>
        {!steps.length ? <div className="workflow-empty"><Workflow size={34} /><h3>搭建你的第一条工作流</h3><p>从左侧加入步骤，再上传一个或多个 PDF。</p><button className="fc-button fc-button--quiet workflow-example" onClick={loadExample}><Sparkles size={14} />载入推荐示例</button><small>隐私清理 → 添加页码 → 智能压缩</small></div> : <div className="workflow-chain">{steps.map((step,index) => <article key={step.id} draggable onDragStart={() => { dragIndex.current = index; }} onDragOver={e => e.preventDefault()} onDrop={() => move(dragIndex.current, index)} className={selected === index ? 'is-selected' : ''} onClick={() => setSelected(index)}><span className="workflow-chain__connector" /><button className="workflow-grip"><GripVertical size={16} /></button><em>{index + 1}</em><ToolIcon id={step.iconId || step.type} size={18} color="currentColor" /><div><strong>{step.name}</strong><small>{step.desc}</small></div><div className="workflow-chain__actions"><button onClick={e => { e.stopPropagation(); move(index,index-1); }}><ArrowUp size={13} /></button><button onClick={e => { e.stopPropagation(); move(index,index+1); }}><ArrowDown size={13} /></button><button onClick={e => { e.stopPropagation(); setSteps(current => current.filter((_,i) => i !== index)); setSelected(-1); }}><Trash2 size={13} /></button></div></article>)}</div>}
        {error && <div className="workspace-notice is-error">{error}</div>}
        <JobStatusPanel initialJob={job} onOpenTasks={onOpenTasks} title="批量处理状态" />
      </main>
      <aside className="suite-panel workflow-settings">
        <div className="suite-panel__heading"><span><Settings2 size={15} /> 步骤设置</span><small>{selected >= 0 ? `第 ${selected + 1} 步` : '选择一个步骤'}</small></div>
        {selected >= 0 && steps[selected] ? <><div className="workflow-settings__title"><ToolIcon id={steps[selected].iconId || steps[selected].type} size={18} color="currentColor" /><div><strong>{steps[selected].name}</strong><small>{steps[selected].desc}</small></div></div><StepFields step={steps[selected]} onChange={next => setSteps(current => current.map((item,index) => index === selected ? next : item))} /></> : <div className="settings-empty"><Settings2 size={28} /><p>点击中间的步骤卡片，在这里调整参数。</p></div>}
      </aside>
    </div>
    <FeatureGuide type="workflow" open={guideOpen} onClose={() => setGuideOpen(false)} />
  </div>;
}
