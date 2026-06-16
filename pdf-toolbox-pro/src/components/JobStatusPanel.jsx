import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Download, ExternalLink, LoaderCircle, XCircle } from 'lucide-react';
import { cancelJob, downloadJob, fetchJob } from '../utils/jobApi';
import { fmtSize } from '../utils/format';

const activeStatuses = ['queued', 'launching', 'running', 'cancelling'];
const statusLabels = {
  queued: '等待中', launching: '启动中', running: '处理中', cancelling: '取消中',
  completed: '已完成', failed: '失败', cancelled: '已取消', expired: '已过期',
};

function ResultDetails({ result }) {
  if (!result || !Object.keys(result).length) return null;
  if (result.profile && result.input_size !== undefined) {
    return (
      <div className="job-result-grid compression-result-grid">
        <span><small>体积变化</small><strong>{fmtSize(result.input_size)} → {fmtSize(result.output_size)}</strong></span>
        <span><small>节省空间</small><strong>{Number(result.savings_percent || 0).toFixed(1)}%</strong></span>
        <span><small>视觉清晰度</small><strong>{Number(result.visual_score || 100).toFixed(2)}%</strong></span>
        <span><small>最终方案</small><strong>{result.selected || result.engine}</strong></span>
      </div>
    );
  }
  if (result.validation) {
    const validation = result.validation;
    return (
      <div className="job-result-grid">
        <span><small>目标标准</small><strong>{result.level}</strong></span>
        <span><small>验证引擎</small><strong>{validation.engine}</strong></span>
        <span><small>合规结果</small><strong>{validation.compliant === true ? '通过' : validation.compliant === false ? '未通过' : '未认证'}</strong></span>
      </div>
    );
  }
  if (result.before && result.after) {
    return (
      <div className="job-result-grid">
        <span><small>清理前风险项</small><strong>{result.before.risk_total ?? 0}</strong></span>
        <span><small>已移除</small><strong>{result.removed ?? 0}</strong></span>
        <span><small>清理后风险项</small><strong>{result.after.risk_total ?? 0}</strong></span>
      </div>
    );
  }
  if (Array.isArray(result.files)) {
    return <div className="job-result-grid"><span><small>已处理文件</small><strong>{result.files.length}</strong></span><span><small>工作流步骤</small><strong>{result.steps?.length ?? 0}</strong></span></div>;
  }
  if (result.output_pages) {
    return <div className="job-result-grid"><span><small>输出页数</small><strong>{result.output_pages}</strong></span><span><small>来源文件</small><strong>{result.source_files}</strong></span></div>;
  }
  if (result.pages) {
    return <div className="job-result-grid"><span><small>输出页数</small><strong>{result.pages}</strong></span><span><small>转换引擎</small><strong>{result.engine}</strong></span></div>;
  }
  return null;
}

export default function JobStatusPanel({ initialJob, onOpenTasks, title = '任务状态' }) {
  const [job, setJob] = useState(initialJob || null);
  const [error, setError] = useState('');
  const active = job && activeStatuses.includes(job.status);

  useEffect(() => {
    const timer = window.setTimeout(() => setJob(initialJob || null), 0);
    return () => window.clearTimeout(timer);
  }, [initialJob]);
  useEffect(() => {
    if (!job?.id || !active) return undefined;
    let cancelled = false;
    const tick = async () => {
      try {
        const value = await fetchJob(job.id);
        if (!cancelled) setJob(value);
      } catch (refreshError) {
        if (!cancelled) setError(refreshError.message);
      }
    };
    const timer = window.setInterval(tick, 1000);
    tick();
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [job?.id, active]);

  if (!job) return null;
  const statusIcon = active ? <LoaderCircle className="spin" size={18} /> : job.status === 'completed' ? <CheckCircle2 size={18} /> : <AlertTriangle size={18} />;

  return (
    <section className={`job-status-panel status-${job.status}`}>
      <header>
        <span className="job-status-panel__icon">{statusIcon}</span>
        <div><strong>{title}</strong><small>{statusLabels[job.status] || job.status}</small></div>
        <em>{job.progress || 0}%</em>
      </header>
      <div className="job-status-panel__progress"><i className={active ? 'is-active' : ''} style={{ width: `${job.progress || 0}%` }} /></div>
      <p>{job.message || '等待状态更新…'}</p>
      {job.error_message && <div className="job-status-panel__error"><XCircle size={15} /> {job.error_message}</div>}
      {error && <div className="job-status-panel__error"><XCircle size={15} /> {error}</div>}
      <ResultDetails result={job.result} />
      <footer>
        {active && <button className="fc-button fc-button--danger" onClick={async () => setJob(await cancelJob(job.id))}><XCircle size={14} /> 取消任务</button>}
        {job.download_ready && <button className="fc-button fc-button--primary" onClick={() => downloadJob(job.id)}><Download size={14} /> 下载结果</button>}
        {onOpenTasks && <button className="fc-button fc-button--quiet" onClick={onOpenTasks}><ExternalLink size={14} /> 任务中心</button>}
      </footer>
    </section>
  );
}
