import { FileText, UploadCloud } from 'lucide-react';

/**
 * Shared upload empty-state used by visual tools.
 * Keeps iconography, spacing and drag feedback consistent across the app.
 */
export default function UploadPrompt({
  getRootProps,
  getInputProps,
  rootProps,
  inputNode,
  isDragActive = false,
  title = '拖入 PDF 开始编辑',
  activeTitle = '松开即可载入 PDF',
  subtitle = '或点击选择本机文件；在线站点会上传服务器临时处理',
  buttonLabel = '选择 PDF',
  className = '',
}) {
  return (
    <div
      {...(rootProps || getRootProps?.() || {})}
      className={`fc-upload-prompt ${isDragActive ? 'is-active' : ''} ${className}`.trim()}
    >
      {inputNode || <input {...(getInputProps?.() || {})} />}
      <span className="fc-upload-prompt__rings" aria-hidden="true" />
      <span className="fc-upload-prompt__icon">
        {isDragActive ? <FileText size={30} /> : <UploadCloud size={30} />}
      </span>
      <strong>{isDragActive ? activeTitle : title}</strong>
      {subtitle && <small>{subtitle}</small>}
      <span className="fc-upload-prompt__button">{buttonLabel}</span>
    </div>
  );
}
