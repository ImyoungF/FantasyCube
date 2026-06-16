import { useState, useCallback, useEffect, useRef } from "react";
import { useDropzone } from "react-dropzone";
import { fmtSize } from "../utils/format";
import { downloadBlob } from "../utils/downloadBlob";
import { ArrowLeft, CheckCircle2, FileArchive, Gauge, Image, Layers3, ShieldCheck, Sparkles, UploadCloud, X } from "lucide-react";
import { createJob, fetchCapabilities } from "../utils/jobApi";
import JobStatusPanel from "./JobStatusPanel";

/* ===== VISUAL MERGE ===== */
export function VisualMerge({ onBack }) {
  const [files, setFiles] = useState([]);
  const [processing, setProcessing] = useState(false);
  const dragIdx = useRef(-1);
  const [dragOver, setDragOver] = useState(-1);

  const onDrop = useCallback(a => {
    setFiles(prev => [...prev, ...a.map(f => ({ name: f.name, size: f.size, file: f }))]);
  }, []);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] } });

  const removeFile = (i) => { setFiles(prev => prev.filter((_,idx) => idx!==i)); };

  const handleDragStart = (i) => { dragIdx.current = i; };
  const handleDragOver = (e, i) => { e.preventDefault(); setDragOver(i); };
  const handleDrop = (i) => {
    if (dragIdx.current >= 0 && dragIdx.current !== i) {
      setFiles(prev => { const np = [...prev]; const [m] = np.splice(dragIdx.current,1); np.splice(i,0,m); return np; });
    }
    dragIdx.current = -1; setDragOver(-1);
  };

  const doMerge = async () => {
    if (files.length < 2) return;
    setProcessing(true);
    try {
      const fd = new FormData();
      files.forEach(f => fd.append("fileInput", f.file));
      const r = await fetch("/api/v1/general/merge-pdfs", { method: "POST", body: fd });
      if (!r.ok) throw new Error("合并失败");
      const blob = await r.blob();
      downloadBlob(blob, "merged.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <div style={{ display:"flex",alignItems:"center",gap:14,padding:"14px 28px",borderBottom:"1px solid var(--glass-border)",background:"var(--glass-bg)",backdropFilter:"saturate(180%) blur(24px)",WebkitBackdropFilter:"saturate(180%) blur(24px)" }}>
        <button onClick={onBack} style={{ border:"none",background:"none",cursor:"pointer",fontSize:18,color:"var(--ink-40)",padding:4 }}>&larr;</button>
        <span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)" }}>📑 合并 PDF</span>
        <span style={{ fontFamily:"var(--font-text)",fontSize:12,color:"var(--ink-40)",marginLeft:10 }}>拖拽排序后合并 · {files.length} 个文件</span>
        <div style={{ flex:1 }} />
        <button onClick={doMerge} disabled={files.length<2||processing} style={{
          padding:"8px 20px",border:"none",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,
          cursor: files.length>=2?"pointer":"default",
          background: files.length>=2 ? "linear-gradient(135deg, var(--blue), #2d8cf0)" : "var(--hairline)",
          color: files.length>=2 ? "#fff" : "var(--ink-40)",
          boxShadow: files.length>=2?"0 2px 8px rgba(0,102,204,0.25)":"none",
        }}>{processing?"处理中…":"确认合并"}</button>
      </div>
      <div style={{ flex:1,overflow:"auto",padding:"24px" }}>
        <div style={{ maxWidth:700,margin:"0 auto" }}>
          <div {...getRootProps({})} style={{ border:"2px dashed",borderColor:isDragActive?"var(--blue)":"var(--hairline)",borderRadius:14,padding:isDragActive?"32px 24px":"24px",textAlign:"center",cursor:"pointer",background:isDragActive?"var(--blue-light)":"var(--parchment)",marginBottom:20,transition:"all 0.25s" }}>
            <input {...getInputProps()} />
            <div style={{ fontSize:28,marginBottom:4 }}>+</div>
            <div style={{ fontFamily:"var(--font-text)",fontSize:13,color:"var(--ink-40)" }}>添加更多 PDF 文件</div>
          </div>
          {files.length === 0 && (
            <div style={{ textAlign:"center",padding:40,color:"var(--ink-40)",fontFamily:"var(--font-text)",fontSize:13 }}>
              拖入 PDF 开始合并（支持多个文件）
            </div>
          )}
          <div style={{ display:"flex",flexDirection:"column",gap:8 }}>
            {files.map((f,i) => (
              <div key={i} draggable onDragStart={()=>handleDragStart(i)} onDragOver={e=>handleDragOver(e,i)} onDrop={()=>handleDrop(i)} onDragEnd={()=>setDragOver(-1)} style={{
                display:"flex",alignItems:"center",gap:12,padding:"12px 16px",borderRadius:10,
                border:"1px solid",borderColor:dragOver===i?"var(--blue)":"var(--hairline)",
                background:dragOver===i?"var(--blue-light)":"#fff",cursor:"grab",
                transition:"all 0.2s",transform:dragOver===i?"scale(1.01)":"scale(1)",
              }}>
                <span style={{ fontSize:12,color:"var(--ink-40)",fontFamily:"var(--font-text)",minWidth:24,textAlign:"center" }}>{i+1}</span>
                <span style={{ fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,color:"var(--ink)",flex:1,overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap" }}>{f.name}</span>
                <span style={{ fontSize:11,color:"var(--ink-20)",fontFamily:"var(--font-mono, monospace)" }}>{fmtSize(f.size)}</span>
                <button onClick={()=>removeFile(i)} style={{ border:"none",background:"none",cursor:"pointer",fontSize:14,color:"var(--red)",padding:"2px 4px" }}>✕</button>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ===== VISUAL COMPRESS ===== */
const COMPRESSION_PROFILES = [
  { id: 'smart', name: '智能推荐', badge: '默认', icon: Sparkles, desc: '无损优化 + 多个高清候选，自动选择通过清晰度校验且体积最小的结果。', floor: 99.0 },
  { id: 'lossless', name: '完全无损', badge: '画质不变', icon: ShieldCheck, desc: '只整理对象、压缩数据流和字体，不重采样图片。适合合同与设计稿。', floor: 100.0 },
  { id: 'balanced', name: '高清压缩', badge: '更小体积', icon: Image, desc: '对超高分辨率图片进行保守降采样，文字与矢量内容保持清晰。', floor: 98.5 },
  { id: 'strong', name: '强力压缩', badge: '最大节省', icon: FileArchive, desc: '为发送与网页上传准备，仍会经过视觉质量门槛检查。', floor: 96.0 },
];

export function VisualCompress({ onBack, onOpenTasks }) {
  const [file, setFile] = useState(null);
  const [profile, setProfile] = useState('smart');
  const [qualityFloor, setQualityFloor] = useState(99.0);
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [capabilities, setCapabilities] = useState(null);

  useEffect(() => {
    let active = true;
    fetchCapabilities().then(value => { if (active) setCapabilities(value); }).catch(() => {});
    return () => { active = false; };
  }, []);

  const onDrop = useCallback(accepted => {
    if (!accepted.length) return;
    setFile(accepted[0]);
    setJob(null);
    setError('');
  }, []);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/pdf': ['.pdf'] },
    maxFiles: 1,
  });

  const selectProfile = next => {
    const definition = COMPRESSION_PROFILES.find(item => item.id === next);
    setProfile(next);
    setQualityFloor(definition?.floor ?? 99.0);
    setJob(null);
  };

  const submit = async () => {
    if (!file) return;
    setError('');
    try {
      const created = await createJob('compress', file, {
        profile,
        qualityFloor: profile === 'lossless' ? 100 : qualityFloor,
        timeout: 900,
      });
      setJob(created);
    } catch (submitError) {
      setError(submitError.message);
    }
  };

  const activeProfile = COMPRESSION_PROFILES.find(item => item.id === profile) || COMPRESSION_PROFILES[0];
  const smartAvailable = Boolean(capabilities?.smart_compression);

  return (
    <div className="visual-suite compress-studio">
      <header className="workspace-topbar">
        <button className="icon-button" onClick={onBack} aria-label="返回"><ArrowLeft size={18} /></button>
        <span className="workspace-topbar__icon"><FileArchive size={21} /></span>
        <div className="workspace-topbar__copy">
          <strong>智能 PDF 压缩</strong>
          <small>先优化结构，再用视觉质量守门选择最小结果</small>
        </div>
        <span className={`compression-engine ${smartAvailable ? 'is-ready' : ''}`}>
          <i /> {smartAvailable ? 'Ghostscript 高清引擎可用' : '当前使用无损引擎'}
        </span>
        <button className="fc-button fc-button--primary" disabled={!file} onClick={submit}>开始压缩</button>
      </header>

      <div className="visual-suite__body compress-studio__body">
        <div className="compress-studio__intro">
          <div>
            <span className="section-eyebrow">QUALITY-AWARE COMPRESSION</span>
            <h2>体积更小，但不盲目牺牲清晰度</h2>
            <p>系统会生成多种压缩候选，对抽样页面进行视觉相似度和文字层校验，只选择达到清晰度门槛的方案。若没有候选更合适，会自动保留无损结果。</p>
          </div>
          <div className="compression-process" aria-label="压缩流程">
            <span><Layers3 size={16} /><strong>结构优化</strong><small>清理冗余对象</small></span>
            <i />
            <span><Image size={16} /><strong>高清候选</strong><small>按需处理图片</small></span>
            <i />
            <span><Gauge size={16} /><strong>清晰度守门</strong><small>低于门槛即淘汰</small></span>
          </div>
        </div>

        <div className="compress-studio__grid">
          <section className="compress-panel">
            <header><span>1</span><div><strong>选择压缩策略</strong><small>智能推荐适合大多数文件</small></div></header>
            <div className="compression-profiles">
              {COMPRESSION_PROFILES.map(item => {
                const Icon = item.icon;
                return (
                  <button key={item.id} className={profile === item.id ? 'is-active' : ''} onClick={() => selectProfile(item.id)}>
                    <span><Icon size={19} /></span>
                    <div><strong>{item.name}<em>{item.badge}</em></strong><small>{item.desc}</small></div>
                    {profile === item.id && <CheckCircle2 size={18} />}
                  </button>
                );
              })}
            </div>

            {profile !== 'lossless' && (
              <div className="quality-floor-card">
                <div><span>最低视觉清晰度</span><strong>{qualityFloor.toFixed(1)}%</strong></div>
                <input type="range" min="94" max="99.8" step="0.1" value={qualityFloor} onChange={event => setQualityFloor(Number(event.target.value))} />
                <p>数值越高越接近原文件；默认 99% 只接受肉眼几乎难以察觉差异的结果。</p>
              </div>
            )}
          </section>

          <section className="compress-panel">
            <header><span>2</span><div><strong>添加 PDF</strong><small>图片型或扫描件通常节省更多</small></div></header>
            {!file ? (
              <div {...getRootProps()} className={`compress-dropzone ${isDragActive ? 'is-active' : ''}`}>
                <input {...getInputProps()} />
                <span><UploadCloud size={27} /></span>
                <strong>{isDragActive ? '松开开始分析' : '拖入一个 PDF'}</strong>
                <small>或点击选择文件 · 文件仅在本机处理</small>
              </div>
            ) : (
              <div className="compress-file-card">
                <span><FileArchive size={24} /></span>
                <div><strong>{file.name}</strong><small>{fmtSize(file.size)} · {activeProfile.name}</small></div>
                <button onClick={() => { setFile(null); setJob(null); }} aria-label="移除文件"><X size={15} /></button>
              </div>
            )}

            <div className="compression-expectation">
              <ShieldCheck size={17} />
              <div>
                <strong>不会为了数字好看强行压缩</strong>
                <p>文本、矢量图形和原页面尺寸会保留；如果压缩候选未达到门槛或反而更大，系统会自动选择无损结果。</p>
              </div>
            </div>
          </section>
        </div>

        {error && <div className="workspace-notice is-error">{error}</div>}
        <JobStatusPanel initialJob={job} onOpenTasks={onOpenTasks} title="智能压缩状态" />
      </div>
    </div>
  );
}
