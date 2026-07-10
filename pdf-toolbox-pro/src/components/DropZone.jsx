import UploadPrompt from './UploadPrompt';

export default function DropZone({ getRootProps, getInputProps, isDragActive }) {
  return (
    <UploadPrompt
      getRootProps={getRootProps}
      getInputProps={getInputProps}
      isDragActive={isDragActive}
      title="拖拽 PDF 到此处"
      activeTitle="松开放入文件"
      subtitle="或点击选择本机文件"
      buttonLabel="选择文件"
      className="standalone-dropzone"
    />
  );
}
