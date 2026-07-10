import { apiFetch } from '../utils/apiFetch';
import { ArrowLeft } from 'lucide-react';
import { ToolIcon } from '../data/icons';
import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { usePagePreview } from "../hooks/usePagePreview";
import { downloadBlob } from "../utils/downloadBlob";
import UploadPrompt from './UploadPrompt';

export function VisualPageNumbers({ onBack }) {
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [start, setStart] = useState(1);
  const [position, setPosition] = useState("bottom");
  const [processing, setProcessing] = useState(false);
  const onDrop = useCallback(a => { if (a.length) { reset(); loadPages(a[0], 80); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] }, maxFiles: 1 });

  const positions = [
    { k:"bottom",label:"底部" },{ k:"top",label:"顶部" },
  ];

  const doAdd = async () => {
    if (!file) return;
    setProcessing(true);
    try {
      const fd = new FormData(); fd.append("fileInput", file);
      fd.append("firstPage", String(start)); fd.append("position", position);
      const r = await apiFetch("/api/v1/misc/add-page-numbers", { method: "POST", body: fd });
      if (!r.ok) throw new Error("添加页码失败");
      const blob = await r.blob();
      downloadBlob(blob, "numbered.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  const getPosStyle = (pos) => {
    return pos === "bottom" ? {bottom:"5%",left:"45%"} : {top:"5%",left:"45%"};
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <div style={{ display:"flex",alignItems:"center",gap:14,padding:"14px 28px",borderBottom:"1px solid var(--glass-border)",background:"var(--glass-bg)",backdropFilter:"saturate(180%) blur(24px)",WebkitBackdropFilter:"saturate(180%) blur(24px)" }}>
        <button className="icon-button" onClick={onBack} aria-label="返回"><ArrowLeft size={18} /></button>
        <span className="workspace-topbar__icon"><ToolIcon id="addPageNumbers" size={22} strokeWidth="1.8" /></span><span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)",marginLeft:12 }}>添加页码</span>
        <span style={{ fontSize:12,color:"var(--ink-40)" }}>起始:</span>
        <input type="number" value={start} onChange={e=>setStart(Number(e.target.value))} min={1} style={{ width:50,padding:"4px 8px",border:"1px solid var(--hairline)",borderRadius:7,fontSize:12 }} />
        <div style={{ flex:1 }} />
        <button onClick={doAdd} disabled={!file||processing} style={{ padding:"8px 20px",border:"none",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,cursor:file?"pointer":"default",background:file?"linear-gradient(135deg, var(--blue), #2d8cf0)":"var(--hairline)",color:"#fff" }}>
          {processing?"处理中…":"确认添加"}
        </button>
      </div>
      <div style={{ flex:1,overflow:"auto",padding:"24px" }}>
        <div style={{ maxWidth:600,margin:"0 auto" }}>
          {!file ? (
            <UploadPrompt
              getRootProps={getRootProps}
              getInputProps={getInputProps}
              isDragActive={isDragActive}
              title="拖入 PDF 添加页码"
              subtitle="载入后可先预览页面，文件将发送至当前 FantasyCube 服务处理"
              buttonLabel="选择 PDF"
            />
          ) : loading ? <div style={{ textAlign:"center",padding:40,color:"var(--ink-40)" }}>加载中…</div> : (
            <>
              <div style={{ display:"flex",gap:6,flexWrap:"wrap",marginBottom:16 }}>
                {positions.map(p => (
                  <button key={p.k} onClick={()=>setPosition(p.k)} style={{ padding:"6px 14px",borderRadius:8,border:"1px solid",borderColor:position===p.k?"var(--blue)":"var(--hairline)",background:position===p.k?"var(--blue-light)":"var(--parchment)",color:position===p.k?"var(--blue)":"var(--ink-40)",fontSize:12,fontWeight:position===p.k?600:400,cursor:"pointer",fontFamily:"var(--font-text)" }}>
                    {p.label}
                  </button>
                ))}
              </div>
              <div style={{ position:"relative",display:"inline-block",border:"1px solid var(--hairline)",borderRadius:10,overflow:"hidden" }}>
                <img src={"data:image/png;base64,"+pages[0].data} alt="Preview" style={{ display:"block",maxWidth:"100%",maxHeight:450 }} />
                <div style={{ position:"absolute",...getPosStyle(position),background:"rgba(0,102,204,0.15)",color:"var(--blue)",fontSize:14,fontWeight:700,padding:"2px 10px",borderRadius:4,fontFamily:"var(--font-text)",pointerEvents:"none" }}>
                  {start}
                </div>
              </div>
            </>
          )}
          {error && <div style={{ marginTop:12,padding:"10px 16px",background:"#fef2f2",borderRadius:8,color:"var(--red)",fontSize:12 }}>{error}</div>}
        </div>
      </div>
    </div>
  );
}
