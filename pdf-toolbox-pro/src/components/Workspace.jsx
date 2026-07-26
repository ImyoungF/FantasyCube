import { lazy, Suspense, useCallback, useEffect, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import {
  ArrowLeft,
  CheckCircle2,
  FileText,
  LoaderCircle,
  ShieldCheck,
  SlidersHorizontal,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import { ToolIcon } from '../data/icons';
import { useFileStore } from '../stores/fileStore';
import { useAPI } from '../hooks/useAPI';
import { fmtSize } from '../utils/format';

const VisualCrop = lazy(() => import('./VisualCrop'));
const VisualAsyncJob = lazy(() => import('./VisualAsyncJob'));
const VisualPrivacyClean = lazy(() => import('./VisualPrivacyClean'));
const VisualPdfA = lazy(() => import('./VisualPdfA'));
const VisualOfficeConvert = lazy(() => import('./VisualOfficeConvert'));
const VisualRotate = lazy(() => import('./VisualPageTools').then(module => ({ default: module.VisualRotate })));
const VisualExtract = lazy(() => import('./VisualPageTools').then(module => ({ default: module.VisualExtract })));
const VisualDelete = lazy(() => import('./VisualPageTools').then(module => ({ default: module.VisualDelete })));
const VisualSplit = lazy(() => import('./VisualMoreTools').then(module => ({ default: module.VisualSplit })));
const VisualWatermark = lazy(() => import('./VisualMoreTools').then(module => ({ default: module.VisualWatermark })));
const VisualMerge = lazy(() => import('./VisualMergeCompress').then(module => ({ default: module.VisualMerge })));
const VisualCompress = lazy(() => import('./VisualMergeCompress').then(module => ({ default: module.VisualCompress })));
const VisualPdfToImages = lazy(() => import('./VisualExtraTools').then(module => ({ default: module.VisualPdfToImages })));
const VisualImagesToPdf = lazy(() => import('./VisualExtraTools').then(module => ({ default: module.VisualImagesToPdf })));
const VisualPageNumbers = lazy(() => import('./VisualExtraTools').then(module => ({ default: module.VisualPageNumbers })));
const VisualRedact = lazy(() => import('./VisualExtraTools').then(module => ({ default: module.VisualRedact })));
const VisualPdfToWord = lazy(() => import('./VisualPdfToWord').then(module => ({ default: module.VisualPdfToWord })));
const VisualPdfToExcel = lazy(() => import('./VisualPdfToExcel').then(module => ({ default: module.VisualPdfToExcel })));
const VisualPdfToText = lazy(() => import('./VisualPdfToText').then(module => ({ default: module.VisualPdfToText })));
const VisualExtractImages = lazy(() => import('./VisualExtractImages').then(module => ({ default: module.VisualExtractImages })));
const VisualRemoveBlanks = lazy(() => import('./VisualRemoveBlanks').then(module => ({ default: module.VisualRemoveBlanks })));
const VisualPdfInfo = lazy(() => import('./VisualPdfInfo').then(module => ({ default: module.VisualPdfInfo })));
const VisualBookmarks = lazy(() => import('./VisualBookmarks').then(module => ({ default: module.VisualBookmarks })));
const VisualScanEnhance = lazy(() => import('./VisualDailyTools').then(module => ({ default: module.VisualScanEnhance })));
const VisualReorderPages = lazy(() => import('./VisualDailyTools').then(module => ({ default: module.VisualReorderPages })));
const VisualPdfLongImage = lazy(() => import('./VisualDailyTools').then(module => ({ default: module.VisualPdfLongImage })));

export default function Workspace({ tool, onBack, assistantPreset }) {
  const files = useFileStore(state => state.files);
  const addFiles = useFileStore(state => state.addFiles);
  const removeFile = useFileStore(state => state.removeFile);
  const clearFiles = useFileStore(state => state.clearFiles);
  const processing = useFileStore(state => state.processing);
  const setProcessing = useFileStore(state => state.setProcessing);
  const { execute } = useAPI();
  const [params, setParams] = useState(() => assistantPreset?.toolId === tool.id ? assistantPreset.values : {});
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    const frame = requestAnimationFrame(() => setMounted(true));
    return () => cancelAnimationFrame(frame);
  }, []);

  const onDrop = useCallback(acceptedFiles => addFiles(acceptedFiles), [addFiles]);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop, noClick: false });
  const lazyView = node => (
    <Suspense fallback={<div className="workspace-loading"><LoaderCircle className="spin" size={24} /> 正在载入工具…</div>}>
      {node}
    </Suspense>
  );

  if (tool.id === 'privacyClean') return lazyView(<VisualPrivacyClean onBack={onBack} />);
  if (tool.id === 'pdfa') return lazyView(<VisualPdfA onBack={onBack} />);
  if (tool.id === 'officeToPdf') return lazyView(<VisualOfficeConvert onBack={onBack} />);
  if (tool.id === 'crop') return lazyView(<VisualCrop onBack={onBack} />);
  if (tool.id === 'rotate') return lazyView(<VisualRotate onBack={onBack} />);
  if (tool.id === 'extractPages') return lazyView(<VisualExtract onBack={onBack} />);
  if (tool.id === 'removePages') return lazyView(<VisualDelete onBack={onBack} />);
  if (tool.id === 'split') return lazyView(<VisualSplit onBack={onBack} />);
  if (tool.id === 'watermark') return lazyView(<VisualWatermark onBack={onBack} />);
  if (tool.id === 'merge') return lazyView(<VisualMerge onBack={onBack} />);
  if (tool.id === 'compress') return lazyView(<VisualCompress onBack={onBack} />);
  if (tool.id === 'pdfToImages') return lazyView(<VisualPdfToImages onBack={onBack} />);
  if (tool.id === 'imagesToPdf') return lazyView(<VisualImagesToPdf onBack={onBack} />);
  if (tool.id === 'addPageNumbers') return lazyView(<VisualPageNumbers onBack={onBack} />);
  if (tool.id === 'redact') return lazyView(<VisualRedact onBack={onBack} />);
  if (tool.id === 'pdfToWord') return lazyView(<VisualPdfToWord onBack={onBack} />);
  if (tool.id === 'pdfToExcel') return lazyView(<VisualPdfToExcel onBack={onBack} />);
  if (tool.id === 'pdfToText') return lazyView(<VisualPdfToText onBack={onBack} />);
  if (tool.id === 'extractImages') return lazyView(<VisualExtractImages onBack={onBack} />);
  if (tool.id === 'removeBlanks') return lazyView(<VisualRemoveBlanks onBack={onBack} />);
  if (tool.id === 'getInfo') return lazyView(<VisualPdfInfo onBack={onBack} />);
  if (tool.id === 'bookmarks') return lazyView(<VisualBookmarks onBack={onBack} />);
  if (tool.id === 'scanEnhance') return lazyView(<VisualScanEnhance onBack={onBack} />);
  if (tool.id === 'reorderPages') return lazyView(<VisualReorderPages onBack={onBack} />);
  if (tool.id === 'pdfLongImage') return lazyView(<VisualPdfLongImage onBack={onBack} />);
  if (tool.id === 'ocr') return lazyView(<VisualAsyncJob operation="ocr" onBack={onBack} />);
  if (tool.id === 'repair') return lazyView(<VisualAsyncJob operation="repair" onBack={onBack} />);

  const updateParam = (name, value) => setParams(current => ({ ...current, [name]: value }));

  const run = async () => {
    if (!files.length || processing) return;
    setProcessing(true);
    setError(null);
    setResult(null);
    try {
      const inputFiles = files.map(item => item.file);
      const response = await execute(tool, tool.multi ? inputFiles : inputFiles[0], params);
      setResult(response);
      const url = URL.createObjectURL(response.blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = response.filename;
      anchor.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (runError) {
      setError(runError.message);
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="workspace-shell">
      <header className="workspace-topbar">
        <button className="icon-button" onClick={onBack} aria-label="返回默认工具"><ArrowLeft size={18} /></button>
        <span className="workspace-topbar__icon"><ToolIcon id={tool.id} size={22} strokeWidth="1.8" /></span>
        <div className="workspace-topbar__copy">
          <strong>{tool.name}</strong>
          <small>{tool.desc}</small>
        </div>
        <span className="workspace-topbar__local"><ShieldCheck size={14} /> 会话隔离</span>
        {files.length > 0 && (
          <button className="fc-button fc-button--quiet" onClick={clearFiles}>
            <Trash2 size={14} /> 清空文件
          </button>
        )}
      </header>

      <div className={`workspace-body ${mounted ? 'is-mounted' : ''}`}>
        <div className="workspace-column">
          <div className="workspace-steps" aria-label="处理步骤">
            <span className={files.length ? 'is-done' : 'is-current'}><i>1</i> 添加文件</span>
            <b />
            <span className={files.length ? 'is-current' : ''}><i>2</i> 设置参数</span>
            <b />
            <span className={result ? 'is-done' : ''}><i>3</i> 导出结果</span>
          </div>

          <div
            {...getRootProps()}
            className={`workspace-dropzone ${isDragActive ? 'is-active' : ''}`}
          >
            <input {...getInputProps()} />
            <span className="workspace-dropzone__halo" aria-hidden="true" />
            <span className="workspace-dropzone__icon">
              {isDragActive ? <FileText size={28} /> : <UploadCloud size={28} />}
            </span>
            <strong>{isDragActive ? '松开即可添加文件' : '拖拽文件到这里'}</strong>
            <small>或点击浏览本机文件 · 单文件默认上限 100 MiB</small>
            <span className="workspace-dropzone__button">选择文件</span>
          </div>

          {files.length > 0 && (
            <div className="workspace-files">
              <div className="workspace-section-title">
                <span><FileText size={15} /> 已添加文件</span>
                <em>{files.length}</em>
              </div>
              <div className="workspace-file-list">
                {files.slice(-6).map((item, index) => (
                  <div className="workspace-file" key={item.id ?? `${item.file.name}-${index}`} style={{ '--file-order': index }}>
                    <span className="workspace-file__icon"><FileText size={18} /></span>
                    <span className="workspace-file__copy">
                      <strong>{item.file.name}</strong>
                      <small>{fmtSize(item.file.size)}</small>
                    </span>
                    <button onClick={() => removeFile(item.id)} aria-label={`移除 ${item.file.name}`}><X size={15} /></button>
                  </div>
                ))}
              </div>
              {files.length > 6 && <div className="workspace-more-files">另有 {files.length - 6} 个文件已加入队列</div>}
            </div>
          )}

          {tool.p?.length > 0 && (
            <div className="workspace-params">
              <div className="workspace-section-title">
                <span><SlidersHorizontal size={15} /> 处理参数</span>
                <em>{tool.p.length}</em>
              </div>
              <div className="workspace-param-grid">
                {tool.p.map(parameter => {
                  const value = params[parameter.n] ?? parameter.d ?? '';
                  return (
                    <label className="workspace-field" key={parameter.n}>
                      <span>{parameter.l}</span>
                      {parameter.t === 'select' ? (
                        <select value={value} onChange={event => updateParam(parameter.n, event.target.value)}>
                          {parameter.o.map(option => <option key={option} value={option}>{option}</option>)}
                        </select>
                      ) : parameter.t === 'color' ? (
                        <span className="workspace-color-field">
                          <input type="color" value={value} onChange={event => updateParam(parameter.n, event.target.value)} />
                          <code>{value}</code>
                        </span>
                      ) : (
                        <input
                          type={parameter.t}
                          value={value}
                          onChange={event => updateParam(parameter.n, event.target.value)}
                          placeholder={parameter.d}
                        />
                      )}
                    </label>
                  );
                })}
              </div>
            </div>
          )}

          <button
            className={`workspace-run ${processing ? 'is-processing' : ''}`}
            disabled={!files.length || processing}
            onClick={run}
          >
            <span className="workspace-run__shine" aria-hidden="true" />
            {processing ? <LoaderCircle className="spin" size={18} /> : <ToolIcon id={tool.id} size={18} color="currentColor" />}
            <span>{processing ? '正在处理，请稍候…' : `开始${tool.name}`}</span>
          </button>

          {result && (
            <div className="workspace-notice is-success">
              <CheckCircle2 size={18} />
              <div><strong>处理完成</strong><span>{result.filename} 已开始下载。</span></div>
            </div>
          )}
          {error && (
            <div className="workspace-notice is-error">
              <X size={18} />
              <div><strong>处理失败</strong><span>{error}</span></div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
