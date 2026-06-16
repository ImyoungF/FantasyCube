import { useToolBase } from "../hooks/useToolBase";

export function VisualPdfToExcel({ onBack }) {
  const { pages, loading, error, file, getRootProps, getInputProps, isDragActive, processing, run } = useToolBase({ dpi: 80 });

  const doConvert = () => {
    const fd = new FormData(); fd.append("fileInput", file);
    run({ url: "/api/v1/convert/pdf/xlsx", formData: fd, filename: "converted.xlsx", errorMsg: "转换失败" });
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <div style={{ display:"flex",alignItems:"center",gap:14,padding:"14px 28px",borderBottom:"1px solid var(--glass-border)",background:"var(--glass-bg)",backdropFilter:"saturate(180%) blur(24px)",WebkitBackdropFilter:"saturate(180%) blur(24px)" }}>
        <button onClick={onBack} style={{ border:"none",background:"none",cursor:"pointer",fontSize:18,color:"var(--ink-40)",padding:4 }}>&larr;</button>
        <span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)" }}>📊 PDF 转 Excel</span>
        <div style={{ flex:1 }} />
        <button onClick={doConvert} disabled={!file||processing} style={{ padding:"8px 20px",border:"none",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,cursor:file?"pointer":"default",background:file?"linear-gradient(135deg, var(--green), #34d399)":"var(--hairline)",color:"#fff",boxShadow:file?"0 2px 8px rgba(48,177,88,0.25)":"none" }}>
          {processing?"转换中…":"转为 Excel"}
        </button>
      </div>
      <div style={{ flex:1,overflow:"auto",padding:"24px" }}>
        <div style={{ maxWidth:960,margin:"0 auto" }}>
          {!file ? (
            <div {...getRootProps({})} style={{ border:"2px dashed",borderColor:isDragActive?"var(--blue)":"var(--hairline)",borderRadius:14,padding:"40px",textAlign:"center",cursor:"pointer",background:isDragActive?"var(--blue-light)":"var(--parchment)" }}>
              <input {...getInputProps()} />
              <div style={{ fontSize:36,marginBottom:8 }}>📄</div>
              <div style={{ fontFamily:"var(--font-text)",fontSize:14,fontWeight:500,color:"var(--ink)" }}>拖入 PDF 预览并提取表格数据为 Excel</div>
            </div>
          ) : loading ? <div style={{ textAlign:"center",padding:40,color:"var(--ink-40)" }}>加载中…</div> : (
            <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(180px, 1fr))",gap:12 }}>
              {pages.slice(0, 20).map((p,i) => (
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
