import { apiFetch } from '../utils/apiFetch';
import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { usePagePreview } from "../hooks/usePagePreview";
import { downloadBlob } from "../utils/downloadBlob";

/* ----- Shared UI ----- */
import { TopBar, Body } from "./VisualShared";

/* ===== VISUAL ROTATE ===== */
export function VisualRotate({ onBack }) {
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [rotations, setRotations] = useState({});
  const [processing, setProcessing] = useState(false);
  const onDrop = useCallback(a => { if (a.length) { reset(); loadPages(a[0]); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] }, maxFiles: 1 });

  const toggleRotate = (pIdx) => setRotations(r => ({ ...r, [pIdx]: ((r[pIdx] || 0) + 90) % 360 }));

  const doRotate = async () => {
    if (!file || !pages.length) return;
    setProcessing(true);
    try {
      const fd = new FormData(); fd.append("fileInput", file); fd.append("rotations", JSON.stringify(rotations));
      const r = await apiFetch("/api/v1/general/rotate-multi", { method: "POST", body: fd });
      if (!r.ok) throw new Error("旋转失败");
      const blob = await r.blob();
      downloadBlob(blob, "rotated.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <TopBar onBack={onBack} iconId="rotate" title="可视化旋转" subtitle="点击页面旋转 90°" action={doRotate} actionLabel={processing?"处理中…":"确认旋转"} hasFile={!!file} />
      <Body dropProps={getRootProps({})} input={<input {...getInputProps()} />} isDragActive={isDragActive} file={file} loading={loading} error={error}>
        {pages.length > 0 && (
          <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(140px, 1fr))",gap:12 }}>
            {pages.map((p,i) => (
              <div key={i} onClick={() => toggleRotate(i)} style={{ cursor:"pointer",padding:6,borderRadius:10,border:"2px solid",borderColor:rotations[i]?"var(--blue)":"var(--hairline)",background:"#fff",position:"relative",transition:"all 0.2s" }}>
                <img src={"data:image/png;base64,"+p.data} alt={"Page "+p.page} style={{ width:"100%",display:"block",borderRadius:6,transform:"rotate("+(rotations[i]||0)+"deg)",transition:"transform 0.3s" }} />
                <div style={{ textAlign:"center",fontSize:11,color:rotations[i]?"var(--blue)":"var(--ink-40)",marginTop:4,fontWeight:rotations[i]?700:400 }}>{p.page} {rotations[i]?rotations[i]+"°":""}</div>
              </div>
            ))}
          </div>
        )}
      </Body>
    </div>
  );
}

/* ===== VISUAL EXTRACT ===== */
export function VisualExtract({ onBack }) {
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [selected, setSelected] = useState(new Set());
  const [processing, setProcessing] = useState(false);
  const onDrop = useCallback(a => { if (a.length) { reset(); loadPages(a[0]); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] }, maxFiles: 1 });

  const toggle = (i) => { setSelected(s => { const ns = new Set(s); ns.has(i) ? ns.delete(i) : ns.add(i); return ns; }); };

  const doExtract = async () => {
    if (!file || selected.size === 0) return;
    setProcessing(true);
    try {
      const fd = new FormData(); fd.append("fileInput", file); fd.append("pageNumbers", [...selected].map(i => i+1).join(","));
      const r = await apiFetch("/api/v1/general/extract-pages", { method: "POST", body: fd });
      if (!r.ok) throw new Error("提取失败");
      const blob = await r.blob();
      downloadBlob(blob, "extracted.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <TopBar onBack={onBack} iconId="extractPages" title="提取页面" subtitle={"已选 "+selected.size+" 页"} action={doExtract} actionLabel={processing?"处理中…":"确认提取"} hasFile={!!file&&selected.size>0} />
      <Body dropProps={getRootProps({})} input={<input {...getInputProps()} />} isDragActive={isDragActive} file={file} loading={loading} error={error}>
        {pages.length > 0 && (
          <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(130px, 1fr))",gap:10 }}>
            {pages.map((p,i) => (
              <div key={i} onClick={() => toggle(i)} style={{ cursor:"pointer",padding:4,borderRadius:10,border:"2px solid",borderColor:selected.has(i)?"var(--blue)":"var(--hairline)",background:selected.has(i)?"var(--blue-light)":"#fff",opacity:selected.has(i)?1:0.85,transition:"all 0.2s" }}>
                <img src={"data:image/png;base64,"+p.data} alt={"Page "+p.page} style={{ width:"100%",display:"block",borderRadius:6 }} />
                <div style={{ textAlign:"center",fontSize:11,color:selected.has(i)?"var(--blue)":"var(--ink-40)",marginTop:3,fontWeight:selected.has(i)?700:400 }}>{selected.has(i)?"✓ ":""}{p.page}</div>
              </div>
            ))}
          </div>
        )}
      </Body>
    </div>
  );
}

/* ===== VISUAL DELETE ===== */
export function VisualDelete({ onBack }) {
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [removed, setRemoved] = useState(new Set());
  const [processing, setProcessing] = useState(false);
  const onDrop = useCallback(a => { if (a.length) { reset(); loadPages(a[0]); } }, [loadPages, reset]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "application/pdf": [".pdf"] }, maxFiles: 1 });

  const toggle = (i) => { setRemoved(s => { const ns = new Set(s); ns.has(i) ? ns.delete(i) : ns.add(i); return ns; }); };

  const doDelete = async () => {
    if (!file || removed.size === 0) return;
    setProcessing(true);
    try {
      const fd = new FormData(); fd.append("fileInput", file); fd.append("pageNumbers", [...removed].map(i => i+1).join(","));
      const r = await apiFetch("/api/v1/general/remove-pages", { method: "POST", body: fd });
      if (!r.ok) throw new Error("删除失败");
      const blob = await r.blob();
      downloadBlob(blob, "pages_removed.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <TopBar onBack={onBack} iconId="removePages" title="删除页面" subtitle={"标记删除 "+removed.size+" 页"} action={doDelete} actionLabel={processing?"处理中…":"确认删除"} hasFile={!!file&&removed.size>0} />
      <Body dropProps={getRootProps({})} input={<input {...getInputProps()} />} isDragActive={isDragActive} file={file} loading={loading} error={error}>
        {pages.length > 0 && (
          <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(130px, 1fr))",gap:10 }}>
            {pages.map((p,i) => (
              <div key={i} onClick={() => toggle(i)} style={{ cursor:"pointer",padding:4,borderRadius:10,border:"2px solid",borderColor:removed.has(i)?"var(--red)":"var(--hairline)",background:removed.has(i)?"#fef2f2":"#fff",opacity:removed.has(i)?0.5:1,transition:"all 0.2s" }}>
                <img src={"data:image/png;base64,"+p.data} alt={"Page "+p.page} style={{ width:"100%",display:"block",borderRadius:6 }} />
                <div style={{ textAlign:"center",fontSize:11,marginTop:3,fontWeight:removed.has(i)?700:400,color:removed.has(i)?"var(--red)":"var(--ink-40)" }}>{removed.has(i)?"✕ 删除":p.page}</div>
              </div>
            ))}
          </div>
        )}
      </Body>
    </div>
  );
}
