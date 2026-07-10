import { apiFetch } from '../utils/apiFetch';
import { useState } from 'react';
import { API } from '../data/tools';

export function useAPI() {
  const [loading, setLoading] = useState(false);

  const execute = async (tool, fileOrFiles, params = {}) => {
    setLoading(true);
    try {
      const fd = new FormData();
      Object.entries(params).forEach(([k, v]) => fd.append(k, v));
      
      const files = Array.isArray(fileOrFiles) ? fileOrFiles : [fileOrFiles];
      files.forEach(f => fd.append('fileInput', f));
      
      const r = await apiFetch(API + '/api/v1/' + (tool.prefix||'general') + '/' + tool.ep, {
        method: 'POST',
        body: fd,
      });
      
      if (!r.ok) {
        const txt = await r.text().catch(() => 'Unknown error');
        throw new Error(txt);
      }
      
      const blob = await r.blob();
      const dispo = r.headers.get('Content-Disposition') || '';
      const m = dispo.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
      const fname = m ? m[1].replace(/['"]/g, '') : 'output';
      
      return { blob, filename: fname };
    } finally {
      setLoading(false);
    }
  };

  return { execute, loading };
}
