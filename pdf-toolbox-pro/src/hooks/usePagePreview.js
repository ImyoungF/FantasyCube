import { apiFetch } from '../utils/apiFetch';
import { useState, useCallback } from 'react';

export function usePagePreview() {
  const [pages, setPages] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [file, setFile] = useState(null);

  const loadPages = useCallback(async (f, dpi = 100, maxPages = 50) => {
    setFile(f); setLoading(true); setError(null); setPages([]);
    try {
      const collected = [];
      let start = 0;
      let reportedTotal = 0;
      while (start !== null && collected.length < maxPages) {
        const fd = new FormData();
        fd.append('fileInput', f);
        fd.append('dpi', String(dpi));
        fd.append('start', String(start));
        fd.append('limit', String(Math.min(12, maxPages - collected.length)));
        const r = await apiFetch('/api/v1/general/preview-all-pages', { method: 'POST', body: fd });
        if (!r.ok) { const t = await r.text(); throw new Error(t || '加载失败'); }
        const data = await r.json();
        if (data.error) throw new Error(data.error);
        collected.push(...(data.pages || []));
        reportedTotal = data.total || collected.length;
        start = data.next_start ?? null;
      }
      setPages(collected);
      setTotal(reportedTotal);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }, []);

  const reset = useCallback(() => {
    setPages([]); setTotal(0); setLoading(false); setError(null); setFile(null);
  }, []);

  return { pages, total, loading, error, file, loadPages, reset, setPages };
}
