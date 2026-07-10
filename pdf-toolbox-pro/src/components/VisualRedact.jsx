import { apiFetch } from '../utils/apiFetch';
import { ArrowLeft } from 'lucide-react';
import { ToolIcon } from '../data/icons';
import { useState, useEffect, useCallback, useRef } from "react";
import { useDropzone } from "react-dropzone";
import { usePagePreview } from "../hooks/usePagePreview";
import { downloadBlob } from "../utils/downloadBlob";
import UploadPrompt from "./UploadPrompt";

export function VisualRedact({ onBack }) {
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [redactions, setRedactions] = useState({});
  const [currentPage, setCurrentPage] = useState(0);
  const [drawing, setDrawing] = useState(false);
  const [drawStart, setDrawStart] = useState(null);
  const [drawRect, setDrawRect] = useState(null);
  const [processing, setProcessing] = useState(false);
  const canvasRef = useRef(null);
  const onDrop = useCallback(a => { if (a.length) { reset(); loadPages(a[0], 120); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] }, maxFiles: 1 });

  useEffect(() => {
    if (!pages.length || !canvasRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    const img = new Image();
    img.onload = () => {
      const maxW = Math.min(700, img.naturalWidth);
      const s = maxW / img.naturalWidth;
      canvas.width = img.naturalWidth * s;
      canvas.height = img.naturalHeight * s;
      ctx.clearRect(0,0,canvas.width,canvas.height);
      ctx.drawImage(img,0,0,canvas.width,canvas.height);
      const pgReds = redactions[currentPage] || [];
      pgReds.forEach(r => { ctx.fillStyle = "rgba(0,0,0,0.8)"; ctx.fillRect(r.x*canvas.width,r.y*canvas.height,r.w*canvas.width,r.h*canvas.height); });
      if (drawRect) { ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillRect(drawRect.x,drawRect.y,drawRect.w,drawRect.h); }
    };
    img.src = "data:image/png;base64," + pages[currentPage]?.data;
  }, [pages, currentPage, redactions, drawRect]);

  const getPos = (e) => { const r = canvasRef.current.getBoundingClientRect(); return { x: e.clientX-r.left, y: e.clientY-r.top }; };

  const handleDown = (e) => { setDrawing(true); const p = getPos(e); setDrawStart(p); setDrawRect(null); };
  const handleMove = (e) => { if (!drawing||!drawStart) return; const p = getPos(e); setDrawRect({ x:Math.min(drawStart.x,p.x),y:Math.min(drawStart.y,p.y),w:Math.abs(p.x-drawStart.x),h:Math.abs(p.y-drawStart.y) }); };
  const handleUp = () => {
    setDrawing(false);
    if (drawRect && drawRect.w > 10 && drawRect.h > 10 && canvasRef.current) {
      const canvas = canvasRef.current;
      const normalizedRect = {
        x: drawRect.x / canvas.width,
        y: drawRect.y / canvas.height,
        w: drawRect.w / canvas.width,
        h: drawRect.h / canvas.height,
      };
      setRedactions(r => ({ ...r, [currentPage]: [...(r[currentPage]||[]), normalizedRect] }));
    }
    setDrawStart(null); setDrawRect(null);
  };

  const undoLast = () => {
    setRedactions(r => { const pg = [...(r[currentPage]||[])]; pg.pop(); const nr = {...r,[currentPage]:pg}; if(!pg.length) delete nr[currentPage]; return nr; });
  };

  const doRedact = async () => {
    if (!file) return;
    setProcessing(true);
    try {
      const allRedactions = Object.entries(redactions).flatMap(([pg, rects]) => rects.map(r => ({ page: Number(pg), x: r.x, y: r.y, w: r.w, h: r.h, normalized: true })));
      const fd = new FormData(); fd.append("fileInput", file); fd.append("redactions", JSON.stringify(allRedactions));
      const r = await apiFetch("/api/v1/security/redact-area", { method: "POST", body: fd });
      if (!r.ok) { const data = await r.json().catch(() => ({})); throw new Error(data.error || "涂抹失败"); }
      const blob = await r.blob();
      downloadBlob(blob, "redacted.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  const totalReds = Object.values(redactions).reduce((a,b) => a + b.length, 0);

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <div style={{ display:"flex",alignItems:"center",gap:14,padding:"14px 28px",borderBottom:"1px solid var(--glass-border)",background:"var(--glass-bg)",backdropFilter:"saturate(180%) blur(24px)",WebkitBackdropFilter:"saturate(180%) blur(24px)" }}>
        <button className="icon-button" onClick={onBack} aria-label="返回"><ArrowLeft size={18} /></button>
        <span className="workspace-topbar__icon"><ToolIcon id="redact" size={22} strokeWidth="1.8" /></span><span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)",marginLeft:12 }}>涂抹修订</span>
        <span style={{ fontSize:12,color:"var(--ink-40)" }}>{totalReds} 处涂抹</span>
        <div style={{ flex:1 }} />
        <button onClick={undoLast} disabled={!(redactions[currentPage]?.length)} style={{ padding:"6px 14px",border:"1px solid var(--hairline)",borderRadius:7,background:"var(--canvas)",fontSize:12,cursor:"pointer",fontFamily:"var(--font-text)" }}>撤销</button>
        <button onClick={doRedact} disabled={!file||!totalReds||processing} style={{ padding:"8px 20px",border:"none",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,cursor:file&&totalReds?"pointer":"default",background:file&&totalReds?"var(--ink)":"var(--hairline)",color:"#fff" }}>
          {processing?"处理中…":"确认涂抹"}
        </button>
      </div>
      <div style={{ flex:1,overflow:"auto",padding:"24px",display:"flex",flexDirection:"column",alignItems:"center",gap:16 }}>
        {!file ? (
          <UploadPrompt
            getRootProps={getRootProps}
            getInputProps={getInputProps}
            isDragActive={isDragActive}
            title="拖入 PDF 开始涂抹修订"
            subtitle="载入后可在页面上框选需要永久删除的内容"
            buttonLabel="选择 PDF"
            className="visual-dropzone"
          />
        ) : loading ? <div style={{ textAlign:"center",padding:40,color:"var(--ink-40)" }}>加载中…</div> : (
          <>
            <div style={{ display:"flex",gap:4,flexWrap:"wrap",justifyContent:"center" }}>
              {pages.map((p,i) => (
                <button key={i} onClick={()=>setCurrentPage(i)} style={{ padding:"4px 10px",borderRadius:6,border:"1px solid",borderColor:currentPage===i?"var(--blue)":"var(--hairline)",background:currentPage===i?"var(--blue-light)":"#fff",fontSize:11,cursor:"pointer",fontFamily:"var(--font-text)",color:currentPage===i?"var(--blue)":"var(--ink-40)" }}>
                  {p.page}{(redactions[i]?.length)?" ("+redactions[i].length+")":""}
                </button>
              ))}
            </div>
            <div style={{ border:"1px solid var(--hairline)",borderRadius:10,overflow:"hidden",cursor:"crosshair" }}>
              <canvas ref={canvasRef} onMouseDown={handleDown} onMouseMove={handleMove} onMouseUp={handleUp} onMouseLeave={handleUp} style={{ display:"block" }} />
            </div>
          </>
        )}
        {error && <div style={{ padding:"10px 16px",background:"#fef2f2",borderRadius:8,color:"var(--red)",fontSize:12 }}>{error}</div>}
      </div>
    </div>
  );
}
