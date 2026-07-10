import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock3,
  Download,
  FileClock,
  LoaderCircle,
  RefreshCw,
  RotateCcw,
  ScanText,
  Trash2,
  Wrench,
  Workflow,
  ShieldCheck,
  Archive,
  Scissors,
  FileOutput,
  XCircle,
} from 'lucide-react';
import { cancelJob, deleteJob, downloadJob, fetchJobs, retryJob } from '../utils/jobApi';
import FeatureGuide, { GuideBanner, GuideButton } from './FeatureGuide';

const labels = { ocr: 'OCR 文字识别', repair: 'PDF 修复', compress: '智能 PDF 压缩', workflow: '批量工作流', privacy_clean: '隐私清理', pdfa: 'PDF/A 归档', page_edit: '页面编辑器', office_convert: 'Office 高保真转换' };
const operationIcons = { ocr: <ScanText size={21} />, repair: <Wrench size={21} />, compress: <Archive size={21} />, workflow: <Workflow size={21} />, privacy_clean: <ShieldCheck size={21} />, pdfa: <Archive size={21} />, page_edit: <Scissors size={21} />, office_convert: <FileOutput size={21} /> };
const statusText = {
  queued: '等待中',
  launching: '启动中',
  running: '处理中',
  cancelling: '取消中',
  completed: '已完成',
  failed: '失败',
  cancelled: '已取消',
  expired: '已过期',
};
const activeStatuses = ['queued', 'launching', 'running', 'cancelling'];

function dateText(value) {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false });
}

function StatusIcon({ status }) {
  if (status === 'completed') return <CheckCircle2 size={15} />;
  if (status === 'failed') return <AlertTriangle size={15} />;
  if (status === 'cancelled' || status === 'expired') return <XCircle size={15} />;
  if (activeStatuses.includes(status)) return <LoaderCircle className="spin" size={15} />;
  return <Clock3 size={15} />;
}

function ActionButton({ children, onClick, danger = false, primary = false, disabled = false }) {
  return (
    <button
      disabled={disabled}
      onClick={onClick}
      className={`task-action ${danger ? 'is-danger' : ''} ${primary ? 'is-primary' : ''}`}
    >
      {children}
    </button>
  );
}

export default function TaskCenter({ onClose }) {
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const [filter, setFilter] = useState('all');
  const [refreshing, setRefreshing] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);

  const refresh = useCallback(async (manual = false) => {
    if (manual) setRefreshing(true);
    try {
      const data = await fetchJobs(100);
      setJobs(data.jobs || []);
      setError('');
    } catch (refreshError) {
      setError(refreshError.message);
    } finally {
      if (manual) window.setTimeout(() => setRefreshing(false), 350);
    }
  }, []);

  const hasActiveJobs = useMemo(
    () => jobs.some(job => activeStatuses.includes(job.status)),
    [jobs],
  );

  useEffect(() => {
    const initial = window.setTimeout(refresh, 0);
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') refresh();
    }, hasActiveJobs ? 1800 : 10000);
    return () => {
      window.clearTimeout(initial);
      window.clearInterval(timer);
    };
  }, [hasActiveJobs, refresh]);

  const counts = useMemo(() => ({
    all: jobs.length,
    active: jobs.filter(job => activeStatuses.includes(job.status)).length,
    completed: jobs.filter(job => job.status === 'completed').length,
    failed: jobs.filter(job => ['failed', 'cancelled', 'expired'].includes(job.status)).length,
  }), [jobs]);

  const visibleJobs = useMemo(() => jobs.filter(job => {
    if (filter === 'all') return true;
    if (filter === 'active') return activeStatuses.includes(job.status);
    if (filter === 'completed') return job.status === 'completed';
    return ['failed', 'cancelled', 'expired'].includes(job.status);
  }), [filter, jobs]);

  const act = async (key, operation) => {
    setBusy(key);
    try {
      await operation();
      await refresh();
    } catch (actionError) {
      setError(actionError.message);
    } finally {
      setBusy('');
    }
  };

  return (
    <div className="task-center">
      <header className="workspace-topbar">
        <button className="icon-button" onClick={onClose} aria-label="返回"><ArrowLeft size={18} /></button>
        <span className="workspace-topbar__icon"><FileClock size={21} /></span>
        <div className="workspace-topbar__copy">
          <strong>任务中心</strong>
          <small>{counts.active ? `${counts.active} 个任务正在执行` : '进度、取消、重试与下载历史'}</small>
        </div>
        <span className={`task-auto-refresh ${counts.active ? 'is-live' : ''}`}><i /> 自动刷新</span>
        <GuideButton onClick={() => setGuideOpen(true)} />
        <button className="fc-button fc-button--quiet" onClick={() => refresh(true)} disabled={refreshing}>
          <RefreshCw className={refreshing ? 'spin' : ''} size={14} /> 刷新
        </button>
      </header>

      <div className="task-center__body">
        <div className="task-center__inner">
          <GuideBanner type="tasks" onOpen={() => setGuideOpen(true)} />
          <section className="task-lifecycle" aria-label="任务生命周期">
            <span><i>1</i><strong>提交任务</strong><small>上传文件与参数</small></span>
            <b />
            <span><i>2</i><strong>安全排队</strong><small>按服务端并发顺序启动</small></span>
            <b />
            <span><i>3</i><strong>隔离处理</strong><small>独立进程显示实时进度</small></span>
            <b />
            <span><i>4</i><strong>下载或清理</strong><small>结果到期自动移除</small></span>
          </section>
          <section className="task-summary">
            <button className={filter === 'all' ? 'is-active' : ''} onClick={() => setFilter('all')}>
              <span><FileClock size={18} /></span><strong>{counts.all}</strong><small>全部任务</small>
            </button>
            <button className={filter === 'active' ? 'is-active' : ''} onClick={() => setFilter('active')}>
              <span><LoaderCircle size={18} /></span><strong>{counts.active}</strong><small>处理中</small>
            </button>
            <button className={filter === 'completed' ? 'is-active' : ''} onClick={() => setFilter('completed')}>
              <span><CheckCircle2 size={18} /></span><strong>{counts.completed}</strong><small>已完成</small>
            </button>
            <button className={filter === 'failed' ? 'is-active' : ''} onClick={() => setFilter('failed')}>
              <span><AlertTriangle size={18} /></span><strong>{counts.failed}</strong><small>需关注</small>
            </button>
          </section>

          <div className="task-filter-row">
            <div>
              <span className="section-eyebrow">BACKGROUND JOBS</span>
              <h2>{filter === 'all' ? '全部任务' : filter === 'active' ? '正在处理' : filter === 'completed' ? '已完成' : '失败与取消'}</h2>
            </div>
            <span>{visibleJobs.length} 条记录</span>
          </div>

          {error && <div className="workspace-notice is-error"><AlertTriangle size={18} /><div><strong>无法更新任务</strong><span>{error}</span></div></div>}

          {!visibleJobs.length && (
            <div className="task-empty">
              <span><FileClock size={28} /></span>
              <h3>{jobs.length ? '当前筛选下没有任务' : '暂无后台任务'}</h3>
              <p>{jobs.length ? '切换上方状态卡查看其他任务。' : '运行 OCR、工作流、页面编辑或归档转换后，进度会实时显示在这里。'}</p>
            </div>
          )}

          <div className="task-list">
            {visibleJobs.map((job, index) => {
              const active = activeStatuses.includes(job.status);
              const retryable = ['failed', 'cancelled'].includes(job.status);
              const operationIcon = operationIcons[job.operation] || <Wrench size={21} />;
              return (
                <article className={`task-card status-${job.status}`} key={job.id} style={{ '--task-order': index }}>
                  <span className="task-card__icon">{operationIcon}</span>
                  <div className="task-card__content">
                    <div className="task-card__title-row">
                      <div>
                        <strong>{labels[job.operation] || job.operation}</strong>
                        <span className={`task-status status-${job.status}`}><StatusIcon status={job.status} /> {statusText[job.status] || job.status}</span>
                      </div>
                      <time>{dateText(job.created_at)}</time>
                    </div>
                    <div className="task-card__filename">{job.original_name}</div>
                    <div className="task-card__message">{job.message || '等待状态更新…'}</div>

                    {(active || job.status === 'completed') && (
                      <div className="task-progress" aria-label={`进度 ${job.progress || 0}%`}>
                        <div className={active ? 'is-active' : ''} style={{ width: `${job.progress || 0}%` }} />
                        <span>{job.progress || 0}%</span>
                      </div>
                    )}

                    {job.error_message && <div className="task-card__error">{job.error_message}</div>}
                  </div>
                  <div className="task-card__actions">
                    {job.download_ready && (
                      <ActionButton primary onClick={() => downloadJob(job.id)}><Download size={13} /> 下载</ActionButton>
                    )}
                    {active && (
                      <ActionButton danger disabled={busy === `cancel-${job.id}`} onClick={() => act(`cancel-${job.id}`, () => cancelJob(job.id))}>
                        <XCircle size={13} /> 取消
                      </ActionButton>
                    )}
                    {retryable && (
                      <ActionButton disabled={busy === `retry-${job.id}`} onClick={() => act(`retry-${job.id}`, () => retryJob(job.id))}>
                        <RotateCcw size={13} /> 重试
                      </ActionButton>
                    )}
                    {!active && (
                      <ActionButton danger disabled={busy === `delete-${job.id}`} onClick={() => act(`delete-${job.id}`, () => deleteJob(job.id))}>
                        <Trash2 size={13} /> 删除
                      </ActionButton>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </div>
      <FeatureGuide type="tasks" open={guideOpen} onClose={() => setGuideOpen(false)} />
    </div>
  );
}
