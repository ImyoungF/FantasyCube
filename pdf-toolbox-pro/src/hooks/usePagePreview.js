import { useState, useCallback } from 'react';

export function usePagePreview() {
  const [pages, setPages] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [file, setFile] = useState(null);

  const loadPages = useCallback(async (f, dpi = 100) => {
    setFile(f); setLoading(true); setError(null); setPages([]);
    try {
      const fd = new FormData();
      fd.append('fileInput', f);
      fd.append('dpi', String(dpi));
      const r = await fetch('/api/v1/general/preview-all-pages', { method: 'POST', body: fd });
      if (!r.ok) { const t = await r.text(); throw new Error(t || '加载失败'); }
      const data = await r.json();
      if (data.error) throw new Error(data.error);
      setPages(data.pages || []);
      setTotal(data.total || data.pages.length);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }, []);

  const reset = useCallback(() => {
    setPages([]); setTotal(0); setLoading(false); setError(null); setFile(null);
  }, []);

  return { pages, total, loading, error, file, loadPages, reset, setPages };
}
