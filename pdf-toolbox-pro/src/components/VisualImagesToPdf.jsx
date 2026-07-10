import { apiFetch } from '../utils/apiFetch';
import { ArrowLeft } from 'lucide-react';
import { ToolIcon } from '../data/icons';
import { useState, useCallback, useEffect, useRef } from "react";
import { useDropzone } from "react-dropzone";
import { downloadBlob } from "../utils/downloadBlob";

export function VisualImagesToPdf({ onBack }) {
  const [images, setImages] = useState([]);
  const [processing, setProcessing] = useState(false);
  const dragIdx = useRef(-1);
  const imagesRef = useRef([]);
  const [dragOver, setDragOver] = useState(-1);
  const onDrop = useCallback(a => {
    const imgs = a.filter(f => f.type.startsWith("image/"));
    if (imgs.length) setImages(prev => [...prev, ...imgs.map(f => ({ name:f.name,size:f.size,file:f,url:URL.createObjectURL(f) }))]);
  }, []);
  useEffect(() => {
    imagesRef.current = images;
  }, [images]);

  useEffect(() => () => {
    imagesRef.current.forEach(image => URL.revokeObjectURL(image.url));
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { "image/*": [".png",".jpg",".jpeg",".webp",".bmp"] } });

  const remove = (i) => { URL.revokeObjectURL(images[i].url); setImages(p=>p.filter((_,idx)=>idx!==i)); };
  const handleDragStart = (i) => { dragIdx.current = i; };
  const handleDragOver = (e,i) => { e.preventDefault(); setDragOver(i); };
  const handleDrop = (i) => { if(dragIdx.current>=0&&dragIdx.current!==i){setImages(p=>{const np=[...p];const[m]=np.splice(dragIdx.current,1);np.splice(i,0,m);return np})}dragIdx.current=-1;setDragOver(-1);};

  const doConvert = async () => {
    if (!images.length) return;
    setProcessing(true);
    try {
      const fd = new FormData();
      images.forEach(img => fd.append("fileInput", img.file));
      const r = await apiFetch("/api/v1/convert/img/pdf", { method: "POST", body: fd });
      if (!r.ok) throw new Error("转换失败");
      const blob = await r.blob();
      downloadBlob(blob, "images.pdf", r);
    } catch (e) { alert(e.message); } finally { setProcessing(false); }
  };

  return (
    <div style={{ flex:1,display:"flex",flexDirection:"column",overflow:"hidden",background:"var(--canvas)" }}>
      <div style={{ display:"flex",alignItems:"center",gap:14,padding:"14px 28px",borderBottom:"1px solid var(--glass-border)",background:"var(--glass-bg)",backdropFilter:"saturate(180%) blur(24px)",WebkitBackdropFilter:"saturate(180%) blur(24px)" }}>
        <button className="icon-button" onClick={onBack} aria-label="返回"><ArrowLeft size={18} /></button>
        <span className="workspace-topbar__icon"><ToolIcon id="imagesToPdf" size={22} strokeWidth="1.8" /></span><span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)",marginLeft:12 }}>图片转 PDF</span>
        <span style={{ fontSize:12,color:"var(--ink-40)" }}>{images.length} 张</span>
        <div style={{ flex:1 }} />
        <button onClick={doConvert} disabled={!images.length||processing} style={{ padding:"8px 20px",border:"none",borderRadius:8,fontFamily:"var(--font-text)",fontSize:13,fontWeight:500,cursor:images.length?"pointer":"default",background:images.length?"linear-gradient(135deg, var(--blue), #2d8cf0)":"var(--hairline)",color:"#fff",boxShadow:images.length?"0 2px 8px rgba(0,102,204,0.25)":"none" }}>
          {processing?"转换中…":"生成 PDF"}
        </button>
      </div>
      <div style={{ flex:1,overflow:"auto",padding:"24px" }}>
        <div style={{ maxWidth:800,margin:"0 auto" }}>
          <div {...getRootProps({})} style={{ border:"2px dashed",borderColor:isDragActive?"var(--blue)":"var(--hairline)",borderRadius:14,padding:"24px",textAlign:"center",cursor:"pointer",background:isDragActive?"var(--blue-light)":"var(--parchment)",marginBottom:20,transition:"all 0.25s" }}>
            <input {...getInputProps()} />
            <div style={{ fontSize:28,marginBottom:4 }}>+</div>
            <div style={{ fontFamily:"var(--font-text)",fontSize:13,color:"var(--ink-40)" }}>添加图片（支持多选）</div>
          </div>
          <div style={{ display:"grid",gridTemplateColumns:"repeat(auto-fill, minmax(120px, 1fr))",gap:10 }}>
            {images.map((img,i) => (
              <div key={i} draggable onDragStart={()=>handleDragStart(i)} onDragOver={e=>handleDragOver(e,i)} onDrop={()=>handleDrop(i)} onDragEnd={()=>setDragOver(-1)} style={{ position:"relative",borderRadius:10,overflow:"hidden",border:"2px solid",borderColor:dragOver===i?"var(--blue)":"var(--hairline)",cursor:"grab",transform:dragOver===i?"scale(1.03)":"scale(1)",transition:"all 0.2s" }}>
                <img src={img.url} alt={img.name} style={{ width:"100%",aspectRatio:"1",objectFit:"cover",display:"block" }} />
                <div style={{ position:"absolute",top:4,right:4 }}>
                  <button onClick={()=>remove(i)} style={{ width:22,height:22,borderRadius:11,border:"none",background:"rgba(0,0,0,0.6)",color:"#fff",fontSize:12,cursor:"pointer" }}>✕</button>
                </div>
                <div style={{ position:"absolute",bottom:0,left:0,right:0,background:"rgba(0,0,0,0.5)",color:"#fff",fontSize:10,padding:"4px 6px",textAlign:"center",overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap" }}>
                  {i+1}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
