import VisualBatchWorkflow from './VisualBatchWorkflow';
export default function PipelinePanel({ onClose, onOpenTasks }) {
  return <VisualBatchWorkflow onBack={onClose} onOpenTasks={onOpenTasks} />;
}
