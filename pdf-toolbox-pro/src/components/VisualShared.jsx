import { ArrowLeft, FileText, LoaderCircle, ShieldCheck, UploadCloud } from 'lucide-react';

export function TopBar({ onBack, title, subtitle, action, actionLabel, hasFile, actionStyle }) {
  const isBusy = typeof actionLabel === 'string' && actionLabel.includes('处理中');
  return (
    <header className="workspace-topbar visual-topbar">
      <button className="icon-button" onClick={onBack} aria-label="返回"><ArrowLeft size={18} /></button>
      <div className="workspace-topbar__copy visual-topbar__copy">
        <strong>{title}</strong>
        <small>{subtitle}</small>
      </div>
      <span className="workspace-topbar__local"><ShieldCheck size={14} /> 本地处理</span>
      {action && (
        <button
          onClick={action}
          disabled={!hasFile}
          className="fc-button fc-button--primary visual-topbar__action"
          style={hasFile && actionStyle ? { background: actionStyle } : undefined}
        >
          {isBusy && <LoaderCircle className="spin" size={15} />}
          {actionLabel}
        </button>
      )}
    </header>
  );
}

export function Body({ dropProps, input, isDragActive, file, loading, error, children }) {
  return (
    <div className="visual-body">
      <div className="visual-body__inner">
        {!file ? (
          <div {...dropProps} className={`visual-dropzone ${isDragActive ? 'is-active' : ''}`}>
            {input}
            <span className="visual-dropzone__rings" aria-hidden="true" />
            <span className="visual-dropzone__icon">
              {isDragActive ? <FileText size={29} /> : <UploadCloud size={29} />}
            </span>
            <strong>{isDragActive ? '松开即可载入 PDF' : '拖入 PDF 开始编辑'}</strong>
            <small>或点击选择本机文件，处理过程不会上传云端</small>
            <span className="visual-dropzone__button">选择 PDF</span>
          </div>
        ) : loading ? (
          <div className="visual-loading">
            <span><LoaderCircle className="spin" size={25} /></span>
            <strong>正在生成页面预览</strong>
            <small>大文件可能需要一点时间，请保持页面开启。</small>
          </div>
        ) : (
          <div className="visual-content-enter">{children}</div>
        )}
        {error && (
          <div className="workspace-notice is-error visual-error">
            <span>!</span>
            <div><strong>操作未完成</strong><span>{error}</span></div>
          </div>
        )}
      </div>
    </div>
  );
}
