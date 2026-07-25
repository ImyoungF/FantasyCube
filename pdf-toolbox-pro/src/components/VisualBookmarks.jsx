import { useEffect, useRef, useState } from 'react';
import { BookOpen, ChevronDown, ChevronRight, Download, FileUp, Plus, Save, Trash2, WandSparkles } from 'lucide-react';
import { apiFetch } from '../utils/apiFetch';
import { downloadBlob } from '../utils/downloadBlob';
import { useToolBase } from '../hooks/useToolBase';
import UploadPrompt from './UploadPrompt';

let nextId = 1;
const makeId = () => `bookmark-${nextId++}`;

function withIds(nodes) {
  return (nodes || []).map(node => ({
    id: makeId(),
    title: String(node.title || ''),
    page: Number(node.page) || 1,
    children: withIds(node.children),
  }));
}

function serialise(nodes) {
  return nodes.map(({ title, page, children }) => ({ title: title.trim(), page: Number(page), children: serialise(children) }));
}

function replaceAt(nodes, path, update) {
  const [index, ...rest] = path;
  return nodes.map((node, current) => {
    if (current !== index) return node;
    if (!rest.length) return update(node);
    return { ...node, children: replaceAt(node.children, rest, update) };
  });
}

function removeAt(nodes, path) {
  const [index, ...rest] = path;
  return nodes.flatMap((node, current) => {
    if (current !== index) return [node];
    if (!rest.length) return [];
    return [{ ...node, children: removeAt(node.children, rest) }];
  });
}

function BookmarkRow({ node, path, depth, selectedPage, onSelect, onChange, onDelete, onAddChild }) {
  const [expanded, setExpanded] = useState(true);
  return (
    <div style={{ marginLeft: depth ? 18 : 0, borderLeft: depth ? '1px solid var(--hairline)' : 'none' }}>
      <div style={{ display: 'flex', gap: 7, alignItems: 'center', padding: '6px 8px', borderRadius: 8, background: selectedPage === node.page ? 'var(--blue-light)' : 'transparent' }}>
        <button type="button" onClick={() => setExpanded(value => !value)} aria-label={expanded ? '收起子书签' : '展开子书签'} style={{ width: 22, height: 25, padding: 0, border: 'none', background: 'transparent', color: 'var(--ink-50)', cursor: node.children.length ? 'pointer' : 'default' }}>
          {node.children.length ? (expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />) : null}
        </button>
        <input value={node.title} onChange={event => onChange(path, { title: event.target.value })} onFocus={() => onSelect(node.page)} aria-label="书签标题" style={{ minWidth: 0, flex: 1, border: '1px solid var(--hairline)', borderRadius: 6, padding: '6px 8px', color: 'var(--ink)', background: '#fff', font: 'inherit', fontSize: 13 }} />
        <label style={{ display: 'flex', alignItems: 'center', gap: 4, color: 'var(--ink-50)', fontSize: 12 }}>页
          <input type="number" min="1" value={node.page} onFocus={() => onSelect(node.page)} onChange={event => onChange(path, { page: event.target.value })} aria-label="目标页码" style={{ width: 58, border: '1px solid var(--hairline)', borderRadius: 6, padding: '6px', color: 'var(--ink)', background: '#fff', font: 'inherit', fontSize: 12 }} />
        </label>
        <button type="button" onClick={() => onAddChild(path)} title="添加子书签" style={miniButton}><Plus size={15} /></button>
        <button type="button" onClick={() => onDelete(path)} title="删除书签及其子项" style={{ ...miniButton, color: 'var(--red)' }}><Trash2 size={15} /></button>
      </div>
      {expanded && node.children.map((child, index) => <BookmarkRow key={child.id} node={child} path={[...path, index]} depth={depth + 1} selectedPage={selectedPage} onSelect={onSelect} onChange={onChange} onDelete={onDelete} onAddChild={onAddChild} />)}
    </div>
  );
}

const miniButton = { display: 'grid', placeItems: 'center', width: 28, height: 28, padding: 0, border: 'none', borderRadius: 6, background: 'transparent', color: 'var(--ink-50)', cursor: 'pointer' };

export function VisualBookmarks({ onBack }) {
  const { pages, total, loading, error, file, getRootProps, getInputProps, isDragActive, processing, setProcessing } = useToolBase({ dpi: 90, maxFiles: 1 });
  const [tree, setTree] = useState([]);
  const [selectedPage, setSelectedPage] = useState(1);
  const [notice, setNotice] = useState('');
  const [minSize, setMinSize] = useState('');
  const [pageNumbers, setPageNumbers] = useState('');
  const [ignorePattern, setIgnorePattern] = useState('');
  const importInput = useRef(null);

  useEffect(() => {
    if (!file) return;
    let active = true;
    const inspect = async () => {
      setProcessing(true); setNotice('正在读取原有书签…');
      try {
        const form = new FormData(); form.append('fileInput', file);
        const response = await apiFetch('/api/v1/bookmarks/inspect', { method: 'POST', body: form });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.error || '读取书签失败');
        if (active) {
          setTree(withIds(payload.bookmarks));
          setSelectedPage(1);
          setNotice(payload.bookmarks.length ? `已载入 ${payload.bookmarks.length} 个顶级书签。` : '该文档还没有书签，可从下方新建或导入。');
        }
      } catch (requestError) {
        if (active) setNotice(requestError.message);
      } finally {
        if (active) setProcessing(false);
      }
    };
    inspect();
    return () => { active = false; };
  }, [file, setProcessing]);

  const changeNode = (path, patch) => setTree(current => replaceAt(current, path, node => ({ ...node, ...patch })));
  const addChild = path => setTree(current => replaceAt(current, path, node => ({ ...node, children: [...node.children, { id: makeId(), title: '新书签', page: node.page, children: [] }] })));
  const addTopLevel = () => setTree(current => [...current, { id: makeId(), title: '新书签', page: selectedPage, children: [] }]);
  const deleteNode = path => setTree(current => removeAt(current, path));

  const exportJson = async () => {
    if (!file) return;
    setProcessing(true);
    try {
      const form = new FormData(); form.append('fileInput', file);
      const response = await apiFetch('/api/v1/bookmarks/export', { method: 'POST', body: form });
      if (!response.ok) throw new Error('导出书签失败');
      downloadBlob(await response.blob(), 'bookmarks.json', response);
    } catch (requestError) { setNotice(requestError.message); } finally { setProcessing(false); }
  };

  const suggest = async () => {
    if (!file || processing) return;
    setProcessing(true); setNotice('正在分析标题样式…');
    try {
      const form = new FormData();
      form.append('fileInput', file);
      if (minSize.trim()) form.append('minSize', minSize.trim());
      if (pageNumbers.trim()) form.append('pageNumbers', pageNumbers.trim());
      if (ignorePattern.trim()) form.append('ignorePattern', ignorePattern.trim());
      const response = await apiFetch('/api/v1/bookmarks/suggest', { method: 'POST', body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || '智能目录生成失败');
      setTree(withIds(payload.bookmarks));
      setNotice(`已生成 ${payload.candidates.length} 个候选项（正文基准 ${payload.analysis.baseline_size ?? '—'} pt，识别阈值 ${payload.analysis.threshold ?? '—'} pt），请检查后再保存。`);
    } catch (requestError) { setNotice(requestError.message); } finally { setProcessing(false); }
  };

  const importJson = async event => {
    const selected = event.target.files?.[0];
    event.target.value = '';
    if (!selected) return;
    try {
      const payload = JSON.parse(await selected.text());
      const imported = Array.isArray(payload) ? payload : payload.bookmarks;
      if (!Array.isArray(imported)) throw new Error('JSON 中未找到 bookmarks 数组');
      setTree(withIds(imported));
      setNotice(`已导入 ${imported.length} 个顶级书签；保存后会写入 PDF。`);
    } catch (importError) { setNotice(importError.message || '无法读取书签文件'); }
  };

  const save = async () => {
    if (!file || processing) return;
    setProcessing(true); setNotice('正在写入书签…');
    try {
      const form = new FormData();
      form.append('fileInput', file);
      form.append('bookmarks', JSON.stringify({ version: 1, bookmarks: serialise(tree) }));
      const response = await apiFetch('/api/v1/bookmarks/apply', { method: 'POST', body: form });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.error || '保存书签失败');
      }
      downloadBlob(await response.blob(), 'bookmarked.pdf', response);
      setNotice('书签已写入新的 PDF，原文件未被修改。');
    } catch (requestError) { setNotice(requestError.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', background: 'var(--canvas)' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '13px 26px', borderBottom: '1px solid var(--glass-border)', background: 'var(--glass-bg)' }}>
        <button type="button" className="icon-button" onClick={onBack} aria-label="返回">←</button>
        <BookOpen size={21} color="var(--blue)" /><div><strong style={{ fontSize: 15 }}>书签工作台</strong><small style={{ display: 'block', color: 'var(--ink-50)', marginTop: 2 }}>先预览和调整，再生成一份带导航的新 PDF</small></div>
        <div style={{ flex: 1 }} />
        <button type="button" onClick={() => importInput.current?.click()} disabled={!file} style={secondaryButton}><FileUp size={15} /> 导入 JSON</button>
        <input ref={importInput} type="file" accept="application/json,.json" onChange={importJson} hidden />
        <button type="button" onClick={suggest} disabled={!file || processing} style={secondaryButton}><WandSparkles size={15} /> 智能生成</button>
        <button type="button" onClick={exportJson} disabled={!file || processing} style={secondaryButton}><Download size={15} /> 导出原书签</button>
        <button type="button" onClick={save} disabled={!file || processing} style={primaryButton}><Save size={15} /> {processing ? '处理中…' : '保存到新 PDF'}</button>
      </header>
      <main style={{ flex: 1, overflow: 'auto', padding: 24 }}>
        {!file ? <UploadPrompt getRootProps={getRootProps} getInputProps={getInputProps} isDragActive={isDragActive} title="拖入 PDF，编辑导航书签" subtitle="支持读取、编辑、JSON 导入导出；原始 PDF 始终保持不变" buttonLabel="选择 PDF" /> : (
          <div style={{ maxWidth: 1240, margin: '0 auto', display: 'grid', gridTemplateColumns: 'minmax(310px, 1fr) minmax(300px, 1.1fr)', gap: 22, alignItems: 'start' }}>
            <section style={panelStyle}>
              <div style={sectionHeader}><div><strong>导航结构</strong><small>{tree.length} 个顶级书签 · 共 {total || '…'} 页</small></div><button type="button" onClick={addTopLevel} style={secondaryButton}><Plus size={15} /> 新建</button></div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 8, padding: 10, marginBottom: 12, borderRadius: 9, background: 'var(--parchment)' }}>
                <label style={optionLabel}>最小字号（可选）<input value={minSize} onChange={event => setMinSize(event.target.value)} type="number" min="1" max="200" placeholder="自动" style={optionInput} /></label>
                <label style={optionLabel}>页面范围（可选）<input value={pageNumbers} onChange={event => setPageNumbers(event.target.value)} placeholder="如 1-10,12" style={optionInput} /></label>
                <label style={optionLabel}>忽略正则（可选）<input value={ignorePattern} onChange={event => setIgnorePattern(event.target.value)} placeholder="如 目录|附录" style={optionInput} /></label>
              </div>
              {tree.length ? <div>{tree.map((node, index) => <BookmarkRow key={node.id} node={node} path={[index]} depth={0} selectedPage={selectedPage} onSelect={setSelectedPage} onChange={changeNode} onDelete={deleteNode} onAddChild={addChild} />)}</div> : <div style={{ color: 'var(--ink-50)', textAlign: 'center', padding: '42px 16px' }}>没有书签。点击“新建”，或导入之前导出的 JSON。</div>}
            </section>
            <section style={panelStyle}>
              <div style={sectionHeader}><div><strong>页面预览</strong><small>点击书签页码可定位对应缩略图</small></div></div>
              {loading ? <div style={{ textAlign: 'center', padding: 42, color: 'var(--ink-50)' }}>正在生成预览…</div> : <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(120px, 1fr))', gap: 10 }}>{pages.map(page => <button type="button" key={page.page} onClick={() => setSelectedPage(page.page)} style={{ padding: 5, border: `2px solid ${selectedPage === page.page ? 'var(--blue)' : 'var(--hairline)'}`, borderRadius: 9, background: '#fff', cursor: 'pointer' }}><img src={`data:image/png;base64,${page.data}`} alt={`第 ${page.page} 页`} style={{ display: 'block', width: '100%', borderRadius: 5 }} /><span style={{ display: 'block', paddingTop: 4, color: 'var(--ink-60)', fontSize: 11 }}>第 {page.page} 页</span></button>)}</div>}
            </section>
          </div>
        )}
        {(notice || error) && <div style={{ maxWidth: 1240, margin: '16px auto 0', padding: '10px 13px', borderRadius: 8, background: error ? '#fef2f2' : 'var(--blue-light)', color: error ? 'var(--red)' : 'var(--ink-70)', fontSize: 13 }}>{error || notice}</div>}
      </main>
    </div>
  );
}

const panelStyle = { background: 'rgba(255,255,255,.72)', border: '1px solid var(--hairline)', borderRadius: 14, padding: 14, boxShadow: '0 8px 30px rgba(16, 24, 40, .04)' };
const sectionHeader = { display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, paddingBottom: 12, marginBottom: 8, borderBottom: '1px solid var(--hairline)' };
const secondaryButton = { display: 'inline-flex', alignItems: 'center', gap: 6, padding: '8px 10px', border: '1px solid var(--hairline)', borderRadius: 7, background: '#fff', color: 'var(--ink)', font: 'inherit', fontSize: 12, cursor: 'pointer' };
const primaryButton = { ...secondaryButton, border: 'none', background: 'linear-gradient(135deg, var(--blue-strong), var(--blue-focus))', color: '#fff', fontWeight: 600 };
const optionLabel = { display: 'grid', gap: 4, color: 'var(--ink-60)', fontSize: 11 };
const optionInput = { width: '100%', minWidth: 0, border: '1px solid var(--hairline)', borderRadius: 6, padding: '6px 7px', color: 'var(--ink)', background: '#fff', font: 'inherit', fontSize: 12 };
