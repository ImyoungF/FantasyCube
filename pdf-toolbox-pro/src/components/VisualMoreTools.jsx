import { apiFetch } from '../utils/apiFetch';
import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { usePagePreview } from "../hooks/usePagePreview";
import { downloadBlob } from "../utils/downloadBlob";
import { TopBar, Body } from "./VisualShared";

/* ===== VISUAL SPLIT ===== */
export function VisualSplit({ onBack }) {
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [splitPoints, setSplitPoints] = useState(new Set());
  const [processing, setProcessing] = useState(false);
  const onDrop = useCallback(a => { if (a.length) { reset(); loadPages(a[0]); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] }, maxFiles: 1 });

  const toggleSplit = (i) => {
    if (i === pages.length - 1) return;
    setSplitPoints(s => { const ns = new Set(s); ns.has(i) ? ns.delete(i) : ns.add(i); return ns; });
  };

  const doSplit = async () => {
    if (!file || splitPoints.size === 0) return;
    setProcessing(true);
    try {
      const fd = new FormData(); fd.append("fileInput", file);
      fd.append("pageNumbers", [...splitPoints].map(i => i+1).join(","));
      const r = await apiFetch("/api/v1/general/split-pages", { method: "POST", body: fd });
      if (!r.ok) throw new Error("拆分失败");
      const blob = await r.blob();
      downloadBlob(blob, "split.zip", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <TopBar onBack={onBack} iconId="split" title="拆分 PDF" subtitle={"在 "+splitPoints.size+" 处拆分"} action={doSplit} actionLabel={processing?"处理中…":"确认拆分"} hasFile={!!file&&splitPoints.size>0} />
      <Body dropProps={getRootProps({})} input={<input {...getInputProps()} />} isDragActive={isDragActive} file={file} loading={loading} error={error}>
        {pages.length > 0 && (
          <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(130px, 1fr))",gap:10 }}>
            {pages.map((p,i) => (
              <div key={i} style={{ position:"relative",display:"flex",flexDirection:"column",gap:4 }}>
                <div onClick={() => toggleSplit(i)} style={{
                  cursor: i===pages.length-1?"default":"pointer",padding:4,borderRadius:10,
                  border:"2px solid",borderColor:splitPoints.has(i)?"var(--blue)":"var(--hairline)",
                  background:splitPoints.has(i)?"var(--blue-light)":"#fff",opacity:splitPoints.has(i)?0.9:1,transition:"all 0.2s",
                }}>
                  <img src={"data:image/png;base64,"+p.data} alt={"Page "+p.page} style={{ width:"100%",display:"block",borderRadius:6 }} />
                </div>
                <div style={{ textAlign:"center",fontSize:11,fontWeight:splitPoints.has(i)?700:400,color:splitPoints.has(i)?"var(--blue)":"var(--ink-40)" }}>
                  {splitPoints.has(i) ? "在此分割" : "第 "+p.page+" 页"}
                </div>
              </div>
            ))}
          </div>
        )}
      </Body>
    </div>
  );
}

/* ===== VISUAL WATERMARK ===== */
export function VisualWatermark({ onBack }) {
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [text, setText] = useState("机密");
  const [position, setPosition] = useState("center");
  const [processing, setProcessing] = useState(false);
  const onDrop = useCallback(a => { if (a.length) { reset(); loadPages(a[0], 120); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] }, maxFiles: 1 });

  const positions = [
    { k:"center", label:"居中" }, { k:"top", label:"顶部" }, { k:"bottom", label:"底部" },
    { k:"left", label:"左侧" }, { k:"right", label:"右侧" },
  ];

  const doWatermark = async () => {
    if (!file) return;
    setProcessing(true);
    try {
      const fd = new FormData(); fd.append("fileInput", file); fd.append("watermarkText", text);
      let x=0,y=0; if(position==="center"){x=300;y=420;} else if(position==="top"){x=300;y=100;} else if(position==="bottom"){x=300;y=740;} else if(position==="left"){x=50;y=420;} else if(position==="right"){x=550;y=420;}
      fd.append("x", String(x)); fd.append("y", String(y));
      const r = await apiFetch("/api/v1/security/add-watermark", { method: "POST", body: fd });
      if (!r.ok) throw new Error("水印添加失败");
      const blob = await r.blob();
      downloadBlob(blob, "watermarked.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <TopBar onBack={onBack} iconId="watermark" title="添加水印" subtitle="可视化预览水印位置" action={doWatermark} actionLabel={processing?"处理中…":"确认添加"} hasFile={!!file} />
      <Body dropProps={getRootProps({})} input={<input {...getInputProps()} />} isDragActive={isDragActive} file={file} loading={loading} error={error}>
        {pages.length > 0 && (
          <div style={{ display:"flex",flexDirection:"column",gap:20 }}>
            {/* Controls */}
            <div style={{ display:"flex",gap:12,flexWrap:"wrap",alignItems:"center" }}>
              <input value={text} onChange={e=>setText(e.target.value)} placeholder="水印文字" style={{
                padding:"8px 14px",border:"1px solid var(--hairline)",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,color:"var(--ink)",outline:"none",width:180,
              }} onFocus={e=>e.target.style.borderColor="var(--blue)"} onBlur={e=>e.target.style.borderColor="var(--hairline)"} />
              {positions.map(p => (
                <button key={p.k} onClick={()=>setPosition(p.k)} style={{
                  padding:"6px 14px",borderRadius:8,border:"1px solid",fontFamily:"var(--font-text)",fontSize:12,cursor:"pointer",
                  borderColor: position===p.k ? "var(--blue)" : "var(--hairline)",
                  background: position===p.k ? "var(--blue-light)" : "var(--parchment)",
                  color: position===p.k ? "var(--blue)" : "var(--ink-40)",fontWeight: position===p.k?600:400,
                }}>{p.label}</button>
              ))}
            </div>
            {/* Page preview with watermark overlay */}
            <div style={{ position:"relative",display:"inline-block",border:"1px solid var(--hairline)",borderRadius:10,overflow:"hidden" }}>
              <img src={"data:image/png;base64,"+pages[0].data} alt="Preview" style={{ display:"block",maxWidth:"100%",maxHeight:500 }} />
              <div style={{
                position:"absolute",
                ...(position==="center"?{top:"48%",left:"43%"}:position==="top"?{top:"5%",left:"40%"}:position==="bottom"?{top:"80%",left:"40%"}:position==="left"?{top:"48%",left:"2%"}:{top:"48%",right:"2%"}),
                color:"rgba(255,0,0,0.7)",fontSize:pages[0]?.height*0.04||24,fontWeight:700,pointerEvents:"none",
                textShadow:"0 1px 3px rgba(255,255,255,0.8)",whiteSpace:"nowrap",fontFamily:"var(--font-text)",
              }}>{text}</div>
            </div>
          </div>
        )}
      </Body>
    </div>
  );
}
