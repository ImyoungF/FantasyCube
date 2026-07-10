import { apiFetch } from '../utils/apiFetch';
import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { usePagePreview } from "./usePagePreview";
import { downloadBlob } from "../utils/downloadBlob";

/**
 * Shared hook for single-PDF tools that need page preview + dropzone.
 * Encapsulates the repeated pattern found in 7+ components.
 *
 * @param {Object} opts
 * @param {number}  opts.dpi       - preview DPI (default 150)
 * @param {number}  opts.maxFiles  - max dropzone files (default 1)
 * @param {string}  opts.acceptType - MIME accept type (default application/pdf)
 * @param {string[]} opts.acceptExt - file extensions (default [".pdf"])
 * @returns {{ pages, loading, error, file, loadPages, reset, processing, setProcessing,
 *             getRootProps, getInputProps, isDragActive, run, download }}
 */
export function useToolBase(opts = {}) {
  const { dpi = 150, maxFiles = 1, acceptType = "application/pdf", acceptExt = [".pdf"] } = opts;
  const { pages, loading, error, file, loadPages, reset } = usePagePreview();
  const [processing, setProcessing] = useState(false);

  const onDrop = useCallback(
    (accepted) => {
      if (accepted.length) {
        reset();
        loadPages(accepted[0], dpi);
      }
    },
    [loadPages, reset, dpi]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { [acceptType]: acceptExt },
    maxFiles,
  });

  /**
   * Execute an API call with standard processing lifecycle.
   * Automatically downloads the result blob.
   * @param {Object} params
   * @param {string} params.url       - API endpoint
   * @param {FormData} params.formData - pre-built FormData
   * @param {string} params.filename  - fallback download filename
   * @param {string} [params.errorMsg] - user-facing error message
   * @param {(r:Response)=>boolean} [params.okCheck] - custom success check
   */
  const run = async ({ url, formData, filename, errorMsg = "操作失败", okCheck }) => {
    if (!file) return;
    setProcessing(true);
    try {
      const r = await apiFetch(url, { method: "POST", body: formData });
      if (okCheck ? !okCheck(r) : !r.ok) throw new Error(errorMsg);
      const blob = await r.blob();
      downloadBlob(blob, filename, r);
    } catch (e) {
      alert(e.message);
    } finally {
      setProcessing(false);
    }
  };

  /** Helper: download a blob directly (for manual download scenarios) */
  const download = (blob, filename, response) => downloadBlob(blob, filename, response);

  return {
    pages, loading, error, file, loadPages, reset,
    processing, setProcessing,
    getRootProps, getInputProps, isDragActive,
    run, download,
  };
}
