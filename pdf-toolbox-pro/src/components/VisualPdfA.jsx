import { useCallback, useEffect, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { Archive, ArrowLeft, BadgeCheck, CircleDashed, FileCheck2, ShieldAlert, UploadCloud } from 'lucide-react';
import { createJob, fetchCapabilities } from '../utils/jobApi';
import { usePagePreview } from '../hooks/usePagePreview';
import JobStatusPanel from './JobStatusPanel';
import { ToolIcon } from '../data/icons';

export default function VisualPdfA({ onBack, onOpenTasks }) {
  const { pages, loading, error: previewError, file, loadPages, reset } = usePagePreview();
  const [level, setLevel] = useState('2b');
  const [capabilities, setCapabilities] = useState(null);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { fetchCapabilities().then(setCapabilities).catch(() => {}); }, []);
  const onDrop = useCallback(accepted => { if (accepted[0]) { reset(); setJob(null); setError(''); loadPages(accepted[0], 85); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, multiple: false, accept: { 'application/pdf': ['.pdf'] } });
  const submit = async () => { if (!file) return; setError(''); try { setJob(await createJob('pdfa', file, { level })); } catch (submitError) { setError(submitError.message); } };
  const available = capabilities?.pdfa_available;
  return <div className="visual-suite pdfa-suite">
    <header className="workspace-topbar"><button className="icon-button" onClick={onBack}><ArrowLeft size={18} /></button><span className="workspace-topbar__icon"><ToolIcon id="pdfa" size={22} strokeWidth="1.8" /></span><div className="workspace-topbar__copy"><strong>PDF/A 归档转换</strong><small>转换后可使用 veraPDF 验证标准合规性</small></div><button className="fc-button fc-button--primary" disabled={!file || !available} onClick={submit}>开始转换与验证</button></header>
    <div className="visual-suite__body pdfa-layout">
      <main className="pdfa-preview">
        {!file ? <div {...getRootProps()} className={`hero-dropzone ${isDragActive ? 'is-active' : ''}`}><input {...getInputProps()} /><span><UploadCloud size={30} /></span><h2>添加需要长期归档的 PDF</h2><p>页面内容保持可视，转换引擎会嵌入字体和 sRGB 输出意图。</p><button>选择 PDF</button></div> : <><div className="pdfa-document"><div className="pdfa-document__pages">{loading ? <CircleDashed className="spin" /> : pages.slice(0,3).map((page,index) => <img key={page.page} style={{ '--stack': index }} src={`data:image/png;base64,${page.data}`} alt="页面预览" />)}</div><div><span className="section-eyebrow">SOURCE DOCUMENT</span><h2>{file.name}</h2><p>{pages.length || '…'} 页 · 目标 {`PDF/A-${level.toUpperCase()}`}</p></div></div><div className="pdfa-journey"><div className={available ? 'is-ready' : 'is-blocked'}><span><FileCheck2 size={19} /></span><strong>结构分析</strong><small>检查字体、颜色与页面对象</small></div><i /><div className={available ? 'is-ready' : 'is-blocked'}><span><Archive size={19} /></span><strong>标准转换</strong><small>Ghostscript + ICC 输出意图</small></div><i /><div className={capabilities?.verapdf ? 'is-ready' : 'is-warning'}><span><BadgeCheck size={19} /></span><strong>合规验证</strong><small>{capabilities?.verapdf ? 'veraPDF 自动验证' : '未安装 veraPDF，仅结构检查'}</small></div></div></>}
        {(error || previewError) && <div className="workspace-notice is-error">{error || previewError}</div>}
        <JobStatusPanel initialJob={job} onOpenTasks={onOpenTasks} title="PDF/A 转换状态" />
      </main>
      <aside className="suite-panel pdfa-settings"><div className="suite-panel__heading"><span><Archive size={15} /> 归档标准</span><small>选择目标级别</small></div>{[['1b','PDF/A-1b','兼容性最高，适合传统档案系统'],['2b','PDF/A-2b','推荐，支持透明度与现代压缩'],['3b','PDF/A-3b','允许嵌入原始附件']].map(([value,title,desc]) => <button key={value} className={level === value ? 'is-selected' : ''} onClick={() => setLevel(value)}><span>{level === value ? <BadgeCheck size={18} /> : <CircleDashed size={18} />}</span><div><strong>{title}</strong><small>{desc}</small></div></button>)}<div className={`engine-card ${available ? 'is-ready' : 'is-missing'}`}>{available ? <BadgeCheck size={18} /> : <ShieldAlert size={18} />}<div><strong>{available ? '转换引擎就绪' : '缺少 PDF/A 引擎'}</strong><small>{available ? `${capabilities?.ghostscript} · ${capabilities?.pdfa_icc?.split('/').pop()}` : '需要 Ghostscript 和 sRGB ICC 配置文件'}</small></div></div></aside>
    </div>
  </div>;
}
