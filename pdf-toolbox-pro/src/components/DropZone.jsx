import { FileText, UploadCloud } from 'lucide-react';

export default function DropZone({ getRootProps, getInputProps, isDragActive }) {
  return (
    <div {...getRootProps()} className={`visual-dropzone standalone-dropzone ${isDragActive ? 'is-active' : ''}`}>
      <input {...getInputProps()} />
      <span className="visual-dropzone__rings" aria-hidden="true" />
      <span className="visual-dropzone__icon">{isDragActive ? <FileText size={30} /> : <UploadCloud size={30} />}</span>
      <strong>{isDragActive ? '松开放入文件' : '拖拽 PDF 到此处'}</strong>
      <small>或点击选择本机文件</small>
      <span className="visual-dropzone__button">选择文件</span>
    </div>
  );
}
