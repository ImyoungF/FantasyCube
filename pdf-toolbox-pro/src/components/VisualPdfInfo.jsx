import { useState } from "react";
import { useToolBase } from "../hooks/useToolBase";

export function VisualPdfInfo({ onBack }) {
  const { pages, loading, error, file, getRootProps, getInputProps, isDragActive, processing, setProcessing } = useToolBase({ dpi: 80 });
  const [info, setInfo] = useState(null);

  const doFetch = async () => {
    if (!file) return;
    setProcessing(true); setInfo(null);
    try {
      const fd = new FormData(); fd.append("fileInput", file);
      const r = await fetch("/api/v1/security/get-info-on-pdf", { method: "POST", body: fd });
      if (!r.ok) throw new Error("获取信息失败");
      const data = await r.json();
      if (data.error) throw new Error(data.error);
      setInfo(data);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <div style={{ display:"flex",alignItems:"center",gap:14,padding:"14px 28px",borderBottom:"1px solid var(--glass-border)",background:"var(--glass-bg)",backdropFilter:"saturate(180%) blur(24px)",WebkitBackdropFilter:"saturate(180%) blur(24px)" }}>
        <button onClick={onBack} style={{ border:"none",background:"none",cursor:"pointer",fontSize:18,color:"var(--ink-40)",padding:4 }}>&larr;</button>
        <span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)" }}>ℹ️ PDF 信息</span>
        <div style={{ flex:1 }} />
        <button onClick={doFetch} disabled={!file||processing} style={{ padding:"8px 20px",border:"none",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,cursor:file?"pointer":"default",background:file?"linear-gradient(135deg, var(--indigo), #6366f1)":"var(--hairline)",color:"#fff",boxShadow:file?"0 2px 8px rgba(99,102,241,0.25)":"none" }}>
          {processing?"查询中…":"查看信息"}
        </button>
      </div>
      <div style={{ flex:1,overflow:"auto",padding:"24px" }}>
        <div style={{ maxWidth:960,margin:"0 auto" }}>
          {!file ? (
            <div {...getRootProps({})} style={{ border:"2px dashed",borderColor:isDragActive?"var(--blue)":"var(--hairline)",borderRadius:14,padding:"40px",textAlign:"center",cursor:"pointer",background:isDragActive?"var(--blue-light)":"var(--parchment)" }}>
              <input {...getInputProps()} />
              <div style={{ fontSize:36,marginBottom:8 }}>📄</div>
              <div style={{ fontFamily:"var(--font-text)",fontSize:14,fontWeight:500,color:"var(--ink)" }}>拖入 PDF 查看文件属性信息</div>
            </div>
          ) : loading ? <div style={{ textAlign:"center",padding:40,color:"var(--ink-40)" }}>加载中…</div> : (
            <div style={{ display:"flex",gap:24,flexWrap:"wrap" }}>
              <div style={{ flex:"1 1 400px",display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(180px, 1fr))",gap:12 }}>
                {pages.slice(0, 20).map((p,i) => (
                  <div key={i} style={{ padding:4,borderRadius:10,border:"1px solid var(--hairline)",background:"#fff" }}>
                    <img src={"data:image/png;base64,"+p.data} alt={"Page "+p.page} style={{ width:"100%",display:"block",borderRadius:6 }} />
                    <div style={{ textAlign:"center",fontSize:11,color:"var(--ink-40)",marginTop:3 }}>第 {p.page} 页</div>
                  </div>
                ))}
              </div>
              {info && (
                <div style={{ flex:"0 0 280px",display:"flex",flexDirection:"column",gap:8 }}>
                  <div style={{ fontSize:14,fontWeight:600,color:"var(--ink)",marginBottom:4 }}>文件属性</div>
                  {Object.entries(info).filter(([k]) => !["error","status"].includes(k)).map(([k,v]) => (
                    <div key={k} style={{ display:"flex",justifyContent:"space-between",padding:"8px 12px",borderRadius:8,background:"var(--parchment)",border:"1px solid var(--hairline)" }}>
                      <span style={{ fontSize:12,color:"var(--ink-60)",fontFamily:"var(--font-text)" }}>{k}</span>
                      <span style={{ fontSize:12,fontWeight:500,color:"var(--ink)",fontFamily:"var(--font-mono, monospace)" }}>{String(v)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
          {error && <div style={{ marginTop:12,padding:"10px 16px",background:"#fef2f2",borderRadius:8,color:"var(--red)",fontSize:12 }}>{error}</div>}
        </div>
      </div>
    </div>
  );
}
