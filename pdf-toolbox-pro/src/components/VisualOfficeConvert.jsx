import { useCallback, useEffect, useMemo, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { ArrowLeft, BadgeCheck, FileOutput, FileSpreadsheet, FileText, MonitorCog, Presentation, ShieldAlert, UploadCloud } from 'lucide-react';
import { createJob, fetchCapabilities } from '../utils/jobApi';
import { fmtSize } from '../utils/format';
import JobStatusPanel from './JobStatusPanel';
import { ToolIcon } from '../data/icons';

const accept = {
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
  'application/msword': ['.doc'],
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
  'application/vnd.ms-excel': ['.xls'],
  'application/vnd.openxmlformats-officedocument.presentationml.presentation': ['.pptx'],
  'application/vnd.ms-powerpoint': ['.ppt'],
  'application/vnd.oasis.opendocument.text': ['.odt'],
  'application/vnd.oasis.opendocument.spreadsheet': ['.ods'],
  'application/vnd.oasis.opendocument.presentation': ['.odp'],
  'application/rtf': ['.rtf'],
};

function DocumentIcon({ ext }) {
  if (['xlsx','xls','ods'].includes(ext)) return <FileSpreadsheet size={42} />;
  if (['pptx','ppt','odp'].includes(ext)) return <Presentation size={42} />;
  return <FileText size={42} />;
}

export default function VisualOfficeConvert({ onBack, onOpenTasks }) {
  const [file, setFile] = useState(null); const [job, setJob] = useState(null); const [error, setError] = useState(''); const [capabilities, setCapabilities] = useState(null);
  useEffect(() => { fetchCapabilities().then(setCapabilities).catch(() => {}); }, []);
  const onDrop = useCallback(accepted => { setFile(accepted[0] || null); setJob(null); setError(''); }, []);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, multiple: false, accept });
  const ext = useMemo(() => file?.name.split('.').pop().toLowerCase() || '', [file]);
  const submit = async () => { if (!file) return; setError(''); try { setJob(await createJob('office-convert', file, { timeout: 600 })); } catch (submitError) { setError(submitError.message); } };
  return <div className="visual-suite office-suite"><header className="workspace-topbar"><button className="icon-button" onClick={onBack}><ArrowLeft size={18} /></button><span className="workspace-topbar__icon"><ToolIcon id="officeToPdf" size={22} strokeWidth="1.8" /></span><div className="workspace-topbar__copy"><strong>LibreOffice 高保真转换</strong><small>尽可能保留 Office 文档的版式、图片、表格与分页</small></div><button className="fc-button fc-button--primary" disabled={!file || !capabilities?.office_available} onClick={submit}>转换为 PDF</button></header><div className="visual-suite__body office-layout"><main>{!file ? <div {...getRootProps()} className={`hero-dropzone ${isDragActive ? 'is-active' : ''}`}><input {...getInputProps()} /><span><UploadCloud size={30} /></span><h2>拖入 Word、Excel 或 PowerPoint</h2><p>支持 DOCX、XLSX、PPTX、ODF 与旧版 Office 格式。</p><button>选择 Office 文件</button></div> : <div className="office-document"><div className={`office-document__icon type-${ext}`}><DocumentIcon ext={ext} /><span>{ext.toUpperCase()}</span></div><div className="office-document__copy"><span className="section-eyebrow">OFFICE SOURCE</span><h2>{file.name}</h2><p>{fmtSize(file.size)} · 转换将在隔离的 LibreOffice 配置目录中运行</p><button {...getRootProps()} className="fc-button fc-button--quiet"><input {...getInputProps()} />更换文件</button></div></div>}<div className="office-flow"><div><span><DocumentIcon ext={ext} /></span><strong>原始文档</strong><small>读取原生版式与资源</small></div><i /><div><span><MonitorCog size={32} /></span><strong>LibreOffice Headless</strong><small>独立进程高保真渲染</small></div><i /><div><span><FileOutput size={32} /></span><strong>标准 PDF</strong><small>尽可能保留分页、字体和图形</small></div></div>{error && <div className="workspace-notice is-error">{error}</div>}<JobStatusPanel initialJob={job} onOpenTasks={onOpenTasks} title="Office 转换状态" /></main><aside className="suite-panel office-engine"><div className="suite-panel__heading"><span><MonitorCog size={15} /> 转换引擎</span><small>服务端能力</small></div><div className={`engine-card ${capabilities?.office_available ? 'is-ready' : 'is-missing'}`}>{capabilities?.office_available ? <BadgeCheck size={19} /> : <ShieldAlert size={19} />}<div><strong>{capabilities?.office_available ? 'LibreOffice 已就绪' : '尚未安装 LibreOffice'}</strong><small>{capabilities?.libreoffice || '安装后即可启用高保真转换'}</small></div></div><ul><li>使用独立用户配置目录</li><li>无界面模式执行，不弹出窗口</li><li>任务超时后自动终止进程</li><li>结果按隐私策略自动过期</li></ul></aside></div></div>;
}
