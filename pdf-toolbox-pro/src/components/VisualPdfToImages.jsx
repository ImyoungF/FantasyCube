import { useState } from "react";
import { useToolBase } from "../hooks/useToolBase";

export function VisualPdfToImages({ onBack }) {
  const [format, setFormat] = useState("png");
  const [dpi, setDpi] = useState(200);
  const { pages, loading, error, file, getRootProps, getInputProps, isDragActive, processing, run } = useToolBase({ dpi: 100 });

  const doConvert = () => {
    const fd = new FormData(); fd.append("fileInput", file);
    fd.append("imageFormat", format); fd.append("dpi", String(dpi));
    run({ url: "/api/v1/convert/pdf/img", formData: fd, filename: "images." + format, errorMsg: "转换失败" });
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <div style={{ display:"flex",alignItems:"center",gap:14,padding:"14px 28px",borderBottom:"1px solid var(--glass-border)",background:"var(--glass-bg)",backdropFilter:"saturate(180%) blur(24px)",WebkitBackdropFilter:"saturate(180%) blur(24px)" }}>
        <button onClick={onBack} style={{ border:"none",background:"none",cursor:"pointer",fontSize:18,color:"var(--ink-40)",padding:4 }}>&larr;</button>
        <span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)" }}>🖼 PDF 转图片</span>
        <select value={format} onChange={e=>setFormat(e.target.value)} style={{ padding:"6px 10px",border:"1px solid var(--hairline)",borderRadius:7,fontFamily:"var(--font-text)",fontSize:12,color:"var(--ink)" }}>
          <option value="png">PNG</option><option value="jpg">JPG</option><option value="webp">WebP</option>
        </select>
        <span style={{ fontSize:12,color:"var(--ink-40)" }}>DPI:</span>
        <input type="number" value={dpi} onChange={e=>setDpi(Number(e.target.value))} min={72} max={300} style={{ width:60,padding:"6px 8px",border:"1px solid var(--hairline)",borderRadius:7,fontFamily:"var(--font-text)",fontSize:12 }} />
        <div style={{ flex:1 }} />
        <button onClick={doConvert} disabled={!file||processing} style={{ padding:"8px 20px",border:"none",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,cursor:file?"pointer":"default",background:file?"linear-gradient(135deg, var(--green), #34d399)":"var(--hairline)",color:"#fff",boxShadow:file?"0 2px 8px rgba(48,177,88,0.25)":"none" }}>
          {processing?"转换中…":"导出图片"}
        </button>
      </div>
      <div style={{ flex:1,overflow:"auto",padding:"24px" }}>
        <div style={{ maxWidth:960,margin:"0 auto" }}>
          {!file ? (
            <div {...getRootProps({})} style={{ border:"2px dashed",borderColor:isDragActive?"var(--blue)":"var(--hairline)",borderRadius:14,padding:"40px",textAlign:"center",cursor:"pointer",background:isDragActive?"var(--blue-light)":"var(--parchment)" }}>
              <input {...getInputProps()} />
              <div style={{ fontSize:36,marginBottom:8 }}>📄</div>
              <div style={{ fontFamily:"var(--font-text)",fontSize:14,fontWeight:500,color:"var(--ink)" }}>拖入 PDF 预览页码</div>
            </div>
          ) : loading ? <div style={{ textAlign:"center",padding:40,color:"var(--ink-40)" }}>加载中…</div> : (
            <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(130px, 1fr))",gap:10 }}>
              {pages.map((p,i) => (
                <div key={i} style={{ padding:4,borderRadius:10,border:"1px solid var(--hairline)",background:"#fff" }}>
                  <img src={"data:image/png;base64,"+p.data} alt={"Page "+p.page} style={{ width:"100%",display:"block",borderRadius:6 }} />
                  <div style={{ textAlign:"center",fontSize:11,color:"var(--ink-40)",marginTop:3 }}>{p.page}</div>
                </div>
              ))}
            </div>
          )}
          {error && <div style={{ marginTop:12,padding:"10px 16px",background:"#fef2f2",borderRadius:8,color:"var(--red)",fontSize:12 }}>{error}</div>}
        </div>
      </div>
    </div>
  );
}
