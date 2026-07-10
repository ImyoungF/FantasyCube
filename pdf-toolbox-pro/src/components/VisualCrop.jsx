import { apiFetch } from '../utils/apiFetch';
import { ArrowLeft } from 'lucide-react';
import { ToolIcon } from '../data/icons';
import { useState, useEffect, useRef, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import UploadPrompt from './UploadPrompt';

export default function VisualCrop({ onBack }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [imgSize, setImgSize] = useState({ w: 0, h: 0 });
  const [crop, setCrop] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [dragCorner, setDragCorner] = useState(null);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const canvasRef = useRef(null);
  const containerRef = useRef(null);

  const onDrop = useCallback(async (accepted) => {
    if (!accepted.length) return;
    const f = accepted[0];
    setFile(f);
    setCrop(null);
    setError(null);
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append('fileInput', f);
      const r = await apiFetch('/api/v1/general/preview-page', { method: 'POST', body: fd });
      if (!r.ok) throw new Error('预览失败');
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      setPreview(url);

      // Get natural image size
      const img = new Image();
      img.onload = () => setImgSize({ w: img.naturalWidth, h: img.naturalHeight });
      img.src = url;
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, accept: { 'application/pdf': ['.pdf'] }, maxFiles: 1 });

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  // Draw canvas
  useEffect(() => {
    if (!preview || !canvasRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    const img = new Image();
    img.onload = () => {
      const maxW = containerRef.current ? containerRef.current.clientWidth - 32 : 700;
      const scale = Math.min(1, maxW / img.naturalWidth);
      canvas.width = img.naturalWidth * scale;
      canvas.height = img.naturalHeight * scale;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

      // Draw crop rect
      if (crop) {
        ctx.strokeStyle = '#0066cc';
        ctx.lineWidth = 2;
        ctx.setLineDash([6, 3]);
        ctx.strokeRect(crop.x, crop.y, crop.w, crop.h);

        // Overlay outside crop
        ctx.fillStyle = 'rgba(0,0,0,0.35)';
        ctx.fillRect(0, 0, canvas.width, crop.y);
        ctx.fillRect(0, crop.y + crop.h, canvas.width, canvas.height - crop.y - crop.h);
        ctx.fillRect(0, crop.y, crop.x, crop.h);
        ctx.fillRect(crop.x + crop.w, crop.y, canvas.width - crop.x - crop.w, crop.h);

        // Corner handles
        const corners = [
          { x: crop.x, y: crop.y }, { x: crop.x + crop.w, y: crop.y },
          { x: crop.x, y: crop.y + crop.h }, { x: crop.x + crop.w, y: crop.y + crop.h },
        ];
        ctx.setLineDash([]);
        ctx.fillStyle = '#fff';
        ctx.strokeStyle = '#0066cc';
        ctx.lineWidth = 1.5;
        corners.forEach(c => {
          ctx.fillRect(c.x - 5, c.y - 5, 10, 10);
          ctx.strokeRect(c.x - 5, c.y - 5, 10, 10);
        });
      }
    };
    img.src = preview;
  }, [preview, crop]);

  // Get canvas coords from mouse event
  const getPos = (e) => {
    const rect = canvasRef.current.getBoundingClientRect();
    const cw = canvasRef.current?.width || 0;
    const ch = canvasRef.current?.height || 0;
    // Guard against imgSize not yet loaded (NaN from w * (cw / 0) = Infinity * 0)
    const maxX = imgSize.w > 0 ? imgSize.w * (cw / imgSize.w) : cw;
    const maxY = imgSize.h > 0 ? imgSize.h * (ch / imgSize.h) : ch;
    return {
      x: Math.max(0, Math.min(e.clientX - rect.left, maxX)),
      y: Math.max(0, Math.min(e.clientY - rect.top, maxY)),
    };
  };

  const handleMouseDown = (e) => {
    if (!canvasRef.current) return;
    const pos = getPos(e);
    const handleSize = 8;

    if (crop) {
      const corners = [
        { x: crop.x, y: crop.y, c: 'tl' },
        { x: crop.x + crop.w, y: crop.y, c: 'tr' },
        { x: crop.x, y: crop.y + crop.h, c: 'bl' },
        { x: crop.x + crop.w, y: crop.y + crop.h, c: 'br' },
      ];
      for (const cr of corners) {
        if (Math.abs(pos.x - cr.x) < handleSize && Math.abs(pos.y - cr.y) < handleSize) {
          setDragCorner(cr.c);
          setDragStart(pos);
          setDragging(true);
          return;
        }
      }
      // Check if inside crop rect (move)
      if (pos.x >= crop.x && pos.x <= crop.x + crop.w && pos.y >= crop.y && pos.y <= crop.y + crop.h) {
        setDragCorner('move');
        setDragStart({ x: pos.x - crop.x, y: pos.y - crop.y });
        setDragging(true);
        return;
      }
    }

    // Start new crop
    setCrop({ x: pos.x, y: pos.y, w: 0, h: 0 });
    setDragCorner('br');
    setDragStart(pos);
    setDragging(true);
  };

  const handleMouseMove = (e) => {
    if (!dragging || !crop) return;
    const pos = getPos(e);
    const cw = canvasRef.current.width;
    const ch = canvasRef.current.height;

    if (dragCorner === 'move') {
      const nw = Math.min(crop.w, cw);
      const nh = Math.min(crop.h, ch);
      const nx = Math.max(0, Math.min(pos.x - dragStart.x, cw - nw));
      const ny = Math.max(0, Math.min(pos.y - dragStart.y, ch - nh));
      setCrop({ x: nx, y: ny, w: nw, h: nh });
    } else {
      let nx = crop.x, ny = crop.y, nw = crop.w, nh = crop.h;
      if (dragCorner.includes('r')) nw = pos.x - crop.x;
      if (dragCorner.includes('l')) { nw = crop.x + crop.w - pos.x; nx = pos.x; }
      if (dragCorner.includes('b')) nh = pos.y - crop.y;
      if (dragCorner.includes('t')) { nh = crop.y + crop.h - pos.y; ny = pos.y; }
      nw = Math.max(10, Math.min(nw, cw - nx));
      nh = Math.max(10, Math.min(nh, ch - ny));
      setCrop({ x: nx, y: ny, w: nw, h: nh });
    }
  };

  const handleMouseUp = () => {
    setDragging(false);
    setDragCorner(null);
  };

  const doCrop = async () => {
    if (!crop || !file || crop.w < 10 || crop.h < 10) return;
    setLoading(true); setError(null);
    try {
      const scaleX = imgSize.w / canvasRef.current.width;
      const scaleY = imgSize.h / canvasRef.current.height;
      const fd = new FormData();
      fd.append('fileInput', file);
      fd.append('x', Math.round(crop.x * scaleX));
      fd.append('y', Math.round(crop.y * scaleY));
      fd.append('width', Math.round(crop.w * scaleX));
      fd.append('height', Math.round(crop.h * scaleY));
      const r = await apiFetch('/api/v1/general/crop', { method: 'POST', body: fd });
      if (!r.ok) throw new Error('裁剪失败');
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'cropped.pdf';
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const ratio = crop && crop.w > 0 && crop.h > 0
    ? (crop.w / crop.h).toFixed(2) : '-';

  const styles = {
    btn: {
      padding: '8px 20px', border: 'none', borderRadius: 8,
      fontFamily: 'var(--font-text)', fontSize: 13, fontWeight: 500,
      cursor: 'pointer', transition: 'all 0.2s var(--ease-smooth)',
    },
    primary: {
      background: 'linear-gradient(135deg, var(--blue), #2d8cf0)',
      color: '#fff', boxShadow: '0 2px 8px rgba(0,102,204,0.25)',
    },
    secondary: {
      background: 'var(--parchment)', color: 'var(--ink-60)',
      border: '1px solid var(--hairline)',
    },
  };

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', background: 'var(--canvas)' }}>
      {/* Top bar */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: 14, padding: '14px 28px',
        borderBottom: '1px solid var(--glass-border)',
        background: 'var(--glass-bg)',
        backdropFilter: 'saturate(180%) blur(24px)',
        WebkitBackdropFilter: 'saturate(180%) blur(24px)',
      }}>
        <button className="icon-button" onClick={onBack} aria-label="返回"><ArrowLeft size={18} /></button>
        <span className="workspace-topbar__icon"><ToolIcon id="crop" size={22} strokeWidth="1.8" /></span><span style={{ fontFamily:"var(--font-text)",fontSize:15,fontWeight:600,color:"var(--ink)",marginLeft:12 }}>可视化裁剪
        </span>
        <div style={{ flex: 1 }} />
        <span style={{ fontSize: 11, color: 'var(--ink-40)', fontFamily: 'var(--font-text)' }}>
          {crop ? `选区: ${Math.round(crop.w)} × ${Math.round(crop.h)} | 比例: ${ratio}` : '拖动鼠标框选裁剪区域'}
        </span>
      </div>

      {/* Body */}
      <div style={{ flex: 1, overflow: 'auto', padding: '24px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>
        <div ref={containerRef} style={{ width: '100%', maxWidth: 800 }}>
          {!file ? (
            <UploadPrompt
              getRootProps={getRootProps}
              getInputProps={getInputProps}
              isDragActive={isDragActive}
              title="拖入 PDF 开始裁剪"
              subtitle="载入后可直接框选页面区域，文件将发送至当前 FantasyCube 服务处理"
              buttonLabel="选择 PDF"
            />
          ) : loading && !preview ? (
            <div style={{ textAlign: 'center', padding: 40, color: 'var(--ink-40)' }}>加载中…</div>
          ) : preview ? (
            <>
              <div style={{
                background: '#f0f0f0', borderRadius: 12, overflow: 'hidden',
                border: '1px solid var(--hairline)', display: 'inline-block',
                cursor: 'crosshair', userSelect: 'none',
              }}>
                <canvas
                  ref={canvasRef}
                  onMouseDown={handleMouseDown}
                  onMouseMove={handleMouseMove}
                  onMouseUp={handleMouseUp}
                  onMouseLeave={handleMouseUp}
                  style={{ display: 'block' }}
                />
              </div>
              <div style={{ display: 'flex', gap: 10, marginTop: 12 }}>
                <button onClick={() => { setFile(null); setPreview(null); setCrop(null); }} style={{ ...styles.btn, ...styles.secondary }}>
                  重新选择
                </button>
                <button onClick={doCrop} disabled={!crop || crop.w < 10 || crop.h < 10 || loading}
                  style={{
                    ...styles.btn, ...styles.primary,
                    opacity: (!crop || crop.w < 10 || crop.h < 10) ? 0.5 : 1,
                    cursor: (!crop || crop.w < 10 || crop.h < 10) ? 'default' : 'pointer',
                  }}>
                  {loading ? '处理中…' : '确认裁剪'}
                </button>
              </div>
            </>
          ) : null}

          {error && (
            <div style={{ padding: '10px 16px', background: '#fef2f2', borderRadius: 8, color: 'var(--red)', fontSize: 12, fontFamily: 'var(--font-text)', marginTop: 8 }}>
              {error}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
