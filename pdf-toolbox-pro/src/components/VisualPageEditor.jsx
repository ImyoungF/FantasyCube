import { apiFetch } from '../utils/apiFetch';
import { useCallback, useMemo, useRef, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { ArrowLeft, Crop, FilePlus2, GripVertical, Redo2, RotateCw, Save, Trash2, Undo2, UploadCloud } from 'lucide-react';
import { createMultiJob } from '../utils/jobApi';
import JobStatusPanel from './JobStatusPanel';
import { ToolIcon } from '../data/icons';

async function previewFile(file, sourceIndex) {
  const collected = [];
  let start = 0;
  while (start !== null && collected.length < 200) {
    const body = new FormData();
    body.append('fileInput', file);
    body.append('dpi', '82');
    body.append('start', String(start));
    body.append('limit', '12');
    const response = await apiFetch('/api/v1/general/preview-all-pages', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || data.error) throw new Error(data.error || `无法预览 ${file.name}`);
    collected.push(...(data.pages || []));
    start = data.next_start ?? null;
  }
  return collected.map(page => ({
    id: crypto.randomUUID(), source: sourceIndex, page: page.page - 1, pageNumber: page.page,
    fileName: file.name, thumbnail: page.data, rotation: 0, crop: null, blank: null,
  }));
}

function clonePages(pages) {
  return pages.map(page => ({ ...page, crop: page.crop ? { ...page.crop } : null, blank: page.blank ? { ...page.blank } : null }));
}

export default function VisualPageEditor({ onBack, onOpenTasks }) {
  const [files, setFiles] = useState([]);
  const [pages, setPages] = useState([]);
  const [selected, setSelected] = useState(new Set());
  const [undoStack, setUndoStack] = useState([]);
  const [redoStack, setRedoStack] = useState([]);
  const [loading, setLoading] = useState(false);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [crop, setCrop] = useState({ left: 0, top: 0, right: 0, bottom: 0 });
  const dragId = useRef(null);

  const commit = updater => {
    setPages(current => {
      setUndoStack(stack => [...stack.slice(-29), clonePages(current)]);
      setRedoStack([]);
      return typeof updater === 'function' ? updater(current) : updater;
    });
  };
  const undo = () => {
    if (!undoStack.length) return;
    const previous = undoStack[undoStack.length - 1];
    setRedoStack(stack => [...stack, clonePages(pages)]);
    setUndoStack(stack => stack.slice(0, -1));
    setPages(clonePages(previous)); setSelected(new Set());
  };
  const redo = () => {
    if (!redoStack.length) return;
    const next = redoStack[redoStack.length - 1];
    setUndoStack(stack => [...stack, clonePages(pages)]);
    setRedoStack(stack => stack.slice(0, -1));
    setPages(clonePages(next)); setSelected(new Set());
  };

  const onDrop = useCallback(async accepted => {
    if (!accepted.length) return;
    setLoading(true); setError(''); setJob(null);
    try {
      const start = files.length;
      const batches = [];
      for (let index = 0; index < accepted.length; index += 1) batches.push(await previewFile(accepted[index], start + index));
      setUndoStack(stack => [...stack.slice(-29), clonePages(pages)]);
      setRedoStack([]);
      setFiles(current => [...current, ...accepted]);
      setPages(current => [...current, ...batches.flat()]);
    } catch (loadError) { setError(loadError.message); }
    finally { setLoading(false); }
  }, [files.length, pages]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { 'application/pdf': ['.pdf'] } });

  const toggle = (id, event) => {
    setSelected(current => {
      const next = new Set(event?.shiftKey ? current : []);
      if (current.has(id) && event?.shiftKey) next.delete(id); else next.add(id);
      return next;
    });
  };
  const selectedPages = useMemo(() => pages.filter(page => selected.has(page.id)), [pages, selected]);
  const rotate = () => commit(current => current.map(page => selected.has(page.id) ? { ...page, rotation: (page.rotation + 90) % 360 } : page));
  const remove = () => { commit(current => current.filter(page => !selected.has(page.id))); setSelected(new Set()); };
  const insertBlank = () => {
    const first = selectedPages[0];
    const blank = { id: crypto.randomUUID(), source: 0, page: 0, pageNumber: 0, fileName: '空白页', thumbnail: null, rotation: 0, crop: null, blank: { width: 595, height: 842 } };
    commit(current => { const copy = [...current]; const anchor = first ? current.findIndex(page => page.id === first.id) + 1 : current.length; copy.splice(anchor, 0, blank); return copy; });
  };
  const applyCrop = () => {
    const width = Math.max(1, 100 - crop.left - crop.right); const height = Math.max(1, 100 - crop.top - crop.bottom);
    const normalized = { x: crop.left / 100, y: crop.top / 100, w: width / 100, h: height / 100 };
    commit(current => current.map(page => selected.has(page.id) && !page.blank ? { ...page, crop: normalized } : page));
  };
  const movePage = targetId => {
    const sourceId = dragId.current;
    if (!sourceId || sourceId === targetId) return;
    commit(current => { const copy = [...current]; const from = copy.findIndex(page => page.id === sourceId); const to = copy.findIndex(page => page.id === targetId); const [item] = copy.splice(from, 1); copy.splice(to, 0, item); return copy; });
  };
  const submit = async () => {
    if (!files.length || !pages.length) return;
    const plan = pages.map(page => page.blank ? { blank: page.blank, rotation: page.rotation } : { source: page.source, page: page.page, rotation: page.rotation, crop: page.crop });
    setError('');
    try { setJob(await createMultiJob('page-edit', files, { plan })); }
    catch (submitError) { setError(submitError.message); }
  };

  return <div className="visual-suite page-editor">
    <header className="workspace-topbar"><button className="icon-button" onClick={onBack}><ArrowLeft size={18} /></button><span className="workspace-topbar__icon"><ToolIcon id="pageEditor" size={22} strokeWidth="1.8" /></span><div className="workspace-topbar__copy"><strong>统一页面编辑器</strong><small>合并、排序、旋转、删除、裁剪与插入空白页</small></div><span className="suite-counter">{pages.length} 页 · 已选 {selected.size}</span><button className="fc-button fc-button--primary" disabled={!pages.length} onClick={submit}><Save size={14} /> 导出编辑结果</button></header>
    <div className="page-editor__toolbar">
      <button {...getRootProps()}><input {...getInputProps()} /><UploadCloud size={15} /> 添加 PDF</button>
      <span />
      <button disabled={!selected.size} onClick={rotate}><RotateCw size={15} /> 旋转</button>
      <button disabled={!selected.size} onClick={remove}><Trash2 size={15} /> 删除</button>
      <button onClick={insertBlank}><FilePlus2 size={15} /> 空白页</button>
      <span />
      <button disabled={!undoStack.length} onClick={undo}><Undo2 size={15} /> 撤销</button>
      <button disabled={!redoStack.length} onClick={redo}><Redo2 size={15} /> 重做</button>
      <button onClick={() => setSelected(new Set(pages.map(page => page.id)))}>全选</button>
      <button onClick={() => setSelected(new Set())}>取消选择</button>
    </div>
    <div className="visual-suite__body page-editor__layout">
      <main className="page-editor__canvas">
        {!pages.length && !loading ? <div {...getRootProps()} className={`hero-dropzone ${isDragActive ? 'is-active' : ''}`}><input {...getInputProps()} /><span><UploadCloud size={30} /></span><h2>添加一个或多个 PDF</h2><p>所有页面会出现在同一块画布中，可直接拖动重新排序。</p><button>选择 PDF</button></div> : <div className="page-grid-editor">{pages.map((page,index) => <article key={page.id} draggable onDragStart={() => { dragId.current = page.id; }} onDragOver={event => event.preventDefault()} onDrop={() => movePage(page.id)} onClick={event => toggle(page.id, event)} className={`${selected.has(page.id) ? 'is-selected' : ''} ${page.blank ? 'is-blank' : ''}`}><button className="page-card-grip"><GripVertical size={14} /></button><em>{index + 1}</em><div className="page-card-sheet" style={{ transform: `rotate(${page.rotation}deg)` }}>{page.thumbnail ? <img src={`data:image/png;base64,${page.thumbnail}`} alt={`第 ${index + 1} 页`} /> : <span>空白页</span>}{page.crop && <i className="page-crop-overlay" style={{ left: `${page.crop.x * 100}%`, top: `${page.crop.y * 100}%`, width: `${page.crop.w * 100}%`, height: `${page.crop.h * 100}%` }} />}</div><footer><strong>{page.blank ? '空白页' : `原第 ${page.pageNumber} 页`}</strong><small title={page.fileName}>{page.fileName}</small></footer>{page.rotation !== 0 && <b>{page.rotation}°</b>}{page.crop && <b className="crop-badge">已裁剪</b>}</article>)}</div>}
        {loading && <div className="editor-loading"><RotateCw className="spin" size={20} /> 正在渲染页面缩略图…</div>}
        {error && <div className="workspace-notice is-error">{error}</div>}
        <JobStatusPanel initialJob={job} onOpenTasks={onOpenTasks} title="页面导出状态" />
      </main>
      <aside className="suite-panel crop-inspector"><div className="suite-panel__heading"><span><Crop size={15} /> 裁剪检查器</span><small>{selected.size ? `应用到 ${selected.size} 页` : '先选择页面'}</small></div><div className="crop-visual"><div className="crop-visual__page"><i style={{ left: `${crop.left}%`, top: `${crop.top}%`, right: `${crop.right}%`, bottom: `${crop.bottom}%` }} /></div></div>{[['left','左边'],['top','上边'],['right','右边'],['bottom','下边']].map(([key,label]) => <label className="crop-slider" key={key}><span>{label}<strong>{crop[key]}%</strong></span><input type="range" min="0" max="45" value={crop[key]} onChange={event => setCrop(current => ({ ...current, [key]: Number(event.target.value) }))} /></label>)}<button className="fc-button fc-button--primary" disabled={!selected.size} onClick={applyCrop}>应用裁剪到选中页面</button><button className="fc-button fc-button--quiet" disabled={!selected.size} onClick={() => commit(current => current.map(page => selected.has(page.id) ? { ...page, crop: null } : page))}>清除选中页面裁剪</button><p>提示：按住 Shift 点击可多选页面，拖动卡片可重新排序。</p></aside>
    </div>
  </div>;
}
