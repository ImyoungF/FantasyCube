import { useCallback, useMemo, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { ArrowLeft, FileSearch2, ShieldCheck, Sparkles, UploadCloud } from 'lucide-react';
import { createJob, inspectPrivacy } from '../utils/jobApi';
import { usePagePreview } from '../hooks/usePagePreview';
import JobStatusPanel from './JobStatusPanel';
import { ToolIcon } from '../data/icons';


export default function VisualPrivacyClean({ onBack, onOpenTasks }) {
  const { pages, loading, error: previewError, file, loadPages, reset } = usePagePreview();
  const [report, setReport] = useState(null);
  const [checking, setChecking] = useState(false);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [options, setOptions] = useState({ metadata: true, annotations: true, links: false, forms: true, attachments: true, javascript: true, layers: true });
  const onDrop = useCallback(async accepted => {
    if (!accepted[0]) return;
    reset(); setReport(null); setJob(null); setError(''); setChecking(true);
    loadPages(accepted[0], 85);
    try { setReport(await inspectPrivacy(accepted[0])); }
    catch (inspectError) { setError(inspectError.message); }
    finally { setChecking(false); }
  }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, multiple: false, accept: { 'application/pdf': ['.pdf'] } });
  const risks = useMemo(() => report ? [
    ['元数据', report.metadata_fields + Number(report.xmp_metadata), 'metadata'],
    ['批注', report.annotations, 'annotations'],
    ['链接', report.links, 'links'],
    ['表单', report.form_fields, 'forms'],
    ['附件', report.attachments, 'attachments'],
    ['脚本/动作', report.javascript + report.open_actions, 'javascript'],
    ['隐藏图层', report.optional_content, 'layers'],
  ] : [], [report]);
  const submit = async () => {
    if (!file) return;
    setError('');
    try { setJob(await createJob('privacy-clean', file, options)); }
    catch (submitError) { setError(submitError.message); }
  };

  return <div className="visual-suite privacy-suite">
    <header className="workspace-topbar"><button className="icon-button" onClick={onBack}><ArrowLeft size={18} /></button><span className="workspace-topbar__icon"><ToolIcon id="privacyClean" size={22} strokeWidth="1.8" /></span><div className="workspace-topbar__copy"><strong>隐私清理</strong><small>扫描并移除 PDF 中的隐藏信息</small></div><button className="fc-button fc-button--primary" disabled={!file || checking} onClick={submit}>执行隐私清理</button></header>
    <div className="visual-suite__body privacy-layout">
      <main className="privacy-preview">
        {!file ? <div {...getRootProps()} className={`hero-dropzone ${isDragActive ? 'is-active' : ''}`}><input {...getInputProps()} /><span><UploadCloud size={30} /></span><h2>{isDragActive ? '松开开始扫描' : '拖入需要检查的 PDF'}</h2><p>上传后会先生成页面缩略图和隐私风险清单，不会立即修改文件。</p><button>选择 PDF</button></div> : <>
          <div className="privacy-document-head"><div><FileSearch2 size={20} /><span><strong>{file.name}</strong><small>{report ? `${report.pages} 页 · ${report.risk_total} 项潜在风险` : '正在分析…'}</small></span></div><button {...getRootProps()} className="fc-button fc-button--quiet"><input {...getInputProps()} />更换文件</button></div>
          <div className="privacy-page-grid">{loading ? <div className="visual-loading"><Sparkles className="spin" size={24} /> 正在生成可视化预览…</div> : pages.slice(0, 16).map((page,index) => <article key={page.page}><img src={`data:image/png;base64,${page.data}`} alt={`第 ${page.page} 页`} /><span>{page.page}</span>{index === 0 && report?.risk_total > 0 && <i>{report.risk_total} 项风险</i>}</article>)}</div>
        </>}
        {(error || previewError) && <div className="workspace-notice is-error">{error || previewError}</div>}
        <JobStatusPanel initialJob={job} onOpenTasks={onOpenTasks} title="隐私清理状态" />
      </main>
      <aside className="suite-panel privacy-inspector">
        <div className="suite-panel__heading"><span><FileSearch2 size={15} /> 风险检查器</span><small>{checking ? '扫描中' : report ? '扫描完成' : '等待文件'}</small></div>
        {report ? <>
          <div className="privacy-score"><span style={{ '--risk': Math.min(report.risk_total, 20) / 20 }}><strong>{report.risk_total}</strong><small>潜在风险项</small></span><p>{report.risk_total ? '建议清理后再对外分享文档。' : '没有发现常见隐藏信息。'}</p></div>
          <div className="risk-list">{risks.map(([label,count,key]) => <button key={key} className={count ? 'has-risk' : ''} onClick={() => setOptions(current => ({ ...current, [key]: !current[key] }))}><span><i>{count}</i><strong>{label}</strong></span><em className={options[key] ? 'is-on' : ''}>{options[key] ? '清理' : '保留'}</em></button>)}</div>
          {Object.keys(report.metadata || {}).length > 0 && <div className="metadata-table"><h4>检测到的元数据</h4>{Object.entries(report.metadata).map(([key,value]) => <div key={key}><span>{key}</span><strong title={value}>{value}</strong></div>)}</div>}
          <label className="privacy-link-toggle"><input type="checkbox" checked={options.links} onChange={e => setOptions(current => ({ ...current, links: e.target.checked }))} />同时移除网页与文档链接</label>
        </> : <div className="settings-empty"><ShieldCheck size={30} /><p>添加 PDF 后，这里会显示元数据、附件、批注、脚本和表单等风险。</p></div>}
      </aside>
    </div>
  </div>;
}
