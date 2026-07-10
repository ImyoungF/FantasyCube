import { useCallback, useEffect, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { cancelJob, createJob, downloadJob, fetchCapabilities, fetchJob } from '../utils/jobApi';
import { TopBar } from './VisualShared';
import { fmtSize } from '../utils/format';
import { FileText } from 'lucide-react';
import UploadPrompt from './UploadPrompt';

const config = {
  ocr: { title:'OCR 文字识别', subtitle:'扫描件转为可搜索 PDF', button:'创建 OCR 任务', iconId:'ocr' },
  repair: { title:'PDF 修复', subtitle:'重建结构、清理对象并优化快速打开', button:'创建修复任务', iconId:'repair' },
};

function Checkbox({ checked, onChange, children }) {
  return <label style={{display:'flex',alignItems:'center',gap:8,fontSize:13,color:'var(--ink-60)',cursor:'pointer'}}>
    <input type="checkbox" checked={checked} onChange={e => onChange(e.target.checked)} />{children}
  </label>;
}

export default function VisualAsyncJob({ operation, onBack, onOpenTasks }) {
  const meta = config[operation];
  const [file, setFile] = useState(null);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [capabilities, setCapabilities] = useState(null);
  const [params, setParams] = useState(operation === 'ocr' ? {
    languages:'chi_sim+eng', deskew:true, rotatePages:true, skipText:true,
    outputType:'pdf', dpi:250, optimize:1,
  } : { linearize:true });

  useEffect(() => { fetchCapabilities().then(setCapabilities).catch(() => {}); }, []);
  const jobId = job?.id;
  const jobStatus = job?.status;
  useEffect(() => {
    if (!jobId || !['queued','launching','running','cancelling'].includes(jobStatus)) return undefined;
    const timer = setInterval(async () => {
      try { setJob(await fetchJob(jobId)); } catch (err) { setError(err.message); }
    }, 1000);
    return () => clearInterval(timer);
  }, [jobId, jobStatus]);

  const onDrop = useCallback(files => {
    setFile(files[0] || null); setJob(null); setError('');
  }, []);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, multiple:false, accept:{'application/pdf':['.pdf']} });

  const submit = async () => {
    if (!file) return;
    setError('');
    try { setJob(await createJob(operation, file, params)); }
    catch (err) { setError(err.message); }
  };
  const active = job && ['queued','launching','running','cancelling'].includes(job.status);

  return <div style={{flex:1,display:'flex',flexDirection:'column',overflow:'hidden',background:'var(--canvas)'}}>
    <TopBar onBack={onBack} iconId={meta.iconId} title={meta.title} subtitle={meta.subtitle} action={submit} actionLabel={active?'处理中…':meta.button} hasFile={!!file && !active} />
    <div style={{flex:1,overflow:'auto',padding:'28px'}}>
      <div style={{maxWidth:760,margin:'0 auto',display:'flex',flexDirection:'column',gap:18}}>
        {capabilities && operation==='ocr' && !capabilities.ocr_available && <div style={{padding:'11px 14px',background:'#fff7ed',color:'#9a3412',borderRadius:9,fontSize:12}}>未检测到 OCR 引擎。请安装 Tesseract；推荐额外安装 OCRmyPDF。</div>}
        {capabilities && operation==='repair' && !capabilities.pikepdf && <div style={{padding:'11px 14px',background:'#eff6ff',color:'#1d4ed8',borderRadius:9,fontSize:12}}>未安装 pikepdf，将自动使用 PyMuPDF 兼容修复模式。</div>}

        {!file ? (
          <UploadPrompt
            getRootProps={getRootProps}
            getInputProps={getInputProps}
            isDragActive={isDragActive}
            title={operation === 'ocr' ? '拖入 PDF 开始 OCR' : '拖入 PDF 开始修复'}
            subtitle="文件会上传至当前服务的隔离任务中处理"
            buttonLabel="选择 PDF"
          />
        ) : (
          <button {...getRootProps()} className="selected-upload-file">
            <input {...getInputProps()} />
            <span><FileText size={24} /></span>
            <div><strong>{file.name}</strong><small>{fmtSize(file.size)} · 点击可更换文件</small></div>
          </button>
        )}

        <div style={{background:'var(--parchment)',border:'1px solid var(--hairline)',borderRadius:13,padding:18,display:'flex',flexDirection:'column',gap:14}}>
          <strong style={{fontSize:13,color:'var(--ink)'}}>处理选项</strong>
          {operation === 'ocr' ? <>
            <label style={{fontSize:12,color:'var(--ink-60)'}}>识别语言
              <input value={params.languages} onChange={e=>setParams({...params,languages:e.target.value})} placeholder="chi_sim+eng" style={{display:'block',width:'100%',marginTop:6,padding:'9px 10px',border:'1px solid var(--hairline)',borderRadius:8,background:'var(--canvas)',color:'var(--ink)'}} />
            </label>
            <div style={{display:'flex',gap:18,flexWrap:'wrap'}}>
              <Checkbox checked={params.deskew} onChange={v=>setParams({...params,deskew:v})}>自动纠偏</Checkbox>
              <Checkbox checked={params.rotatePages} onChange={v=>setParams({...params,rotatePages:v})}>自动旋转</Checkbox>
              <Checkbox checked={params.skipText} onChange={v=>setParams({...params,skipText:v})}>跳过已有文字页</Checkbox>
            </div>
            <label style={{fontSize:12,color:'var(--ink-60)'}}>输出格式
              <select value={params.outputType} onChange={e=>setParams({...params,outputType:e.target.value})} style={{display:'block',width:'100%',marginTop:6,padding:'9px 10px',border:'1px solid var(--hairline)',borderRadius:8,background:'var(--canvas)',color:'var(--ink)'}}>
                <option value="pdf">可搜索 PDF</option><option value="pdfa">PDF/A（需要 OCRmyPDF）</option>
              </select>
            </label>
          </> : <Checkbox checked={params.linearize} onChange={v=>setParams({...params,linearize:v})}>优化为网页快速打开（线性化）</Checkbox>}
        </div>

        {job && <div style={{background:'var(--parchment)',border:'1px solid var(--hairline)',borderRadius:13,padding:18}}>
          <div style={{display:'flex',alignItems:'center',gap:10}}><strong style={{fontSize:13,color:'var(--ink)'}}>任务状态</strong><span style={{fontSize:12,color:'var(--blue)'}}>{job.status}</span><div style={{flex:1}}/><span style={{fontSize:12,color:'var(--ink-40)'}}>{job.progress || 0}%</span></div>
          <div style={{height:8,borderRadius:999,background:'var(--hairline)',overflow:'hidden',marginTop:11}}><div style={{height:'100%',width:`${job.progress || 0}%`,background:'linear-gradient(90deg,var(--blue),#52a7ff)',transition:'width .3s'}} /></div>
          <div style={{fontSize:12,color:'var(--ink-60)',marginTop:10}}>{job.message}</div>
          {job.error_message && <div style={{fontSize:12,color:'#b91c1c',background:'#fef2f2',padding:'9px 11px',borderRadius:8,marginTop:10}}>{job.error_message}</div>}
          <div style={{display:'flex',gap:8,marginTop:14}}>
            {active && <button onClick={async()=>setJob(await cancelJob(job.id))} style={{padding:'7px 13px',border:'1px solid #fecdd3',background:'#fff1f2',color:'#be123c',borderRadius:8,cursor:'pointer'}}>取消</button>}
            {job.download_ready && <button onClick={()=>downloadJob(job.id)} style={{padding:'7px 13px',border:'none',background:'var(--blue)',color:'#fff',borderRadius:8,cursor:'pointer'}}>下载结果</button>}
            <button onClick={onOpenTasks} style={{padding:'7px 13px',border:'1px solid var(--hairline)',background:'var(--canvas)',color:'var(--ink-60)',borderRadius:8,cursor:'pointer'}}>打开任务中心</button>
          </div>
        </div>}
        {error && <div style={{padding:'10px 14px',borderRadius:9,background:'#fef2f2',color:'#b91c1c',fontSize:12}}>{error}</div>}
      </div>
    </div>
  </div>;
}
