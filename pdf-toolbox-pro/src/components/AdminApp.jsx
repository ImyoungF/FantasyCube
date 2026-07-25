import { useCallback, useEffect, useState } from 'react';
import { Activity, Bot, CheckCircle2, FileClock, LogOut, RefreshCw, RotateCcw, ShieldAlert, ShieldCheck, Sparkles, Trash2, XCircle } from 'lucide-react';

const api = async (path, options = {}, csrf = '') => {
  const headers = { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...(options.headers || {}) };
  if (csrf) headers['X-FantasyCube-Admin-CSRF'] = csrf;
  const response = await fetch(path, { ...options, headers, credentials: 'same-origin' });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || '请求失败');
  return body;
};

const formatBytes = value => new Intl.NumberFormat('zh-CN', { notation: 'compact', maximumFractionDigits: 1 }).format(Number(value || 0));
const formatTime = value => value ? new Date(value.replace(' ', 'T')).toLocaleString('zh-CN', { hour12: false }) : '—';

function AdminAtmosphere() {
  return <div className="admin-atmosphere" aria-hidden="true"><span className="admin-atmosphere__grid" /><span className="admin-atmosphere__halo admin-atmosphere__halo--one" /><span className="admin-atmosphere__halo admin-atmosphere__halo--two" /></div>;
}

function Login({ onAuthenticated }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const submit = async event => {
    event.preventDefault(); setLoading(true); setError('');
    try { onAuthenticated(await api('/api/v1/admin/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) })); }
    catch (requestError) { setError(requestError.message); }
    finally { setLoading(false); }
  };
  return <main className="admin-login"><AdminAtmosphere /><form className="admin-login__form" onSubmit={submit}>
    <span className="admin-login__icon"><ShieldCheck size={26} /></span><h1>管理员后台</h1><p>仅限服务维护人员访问。登录会被记录到审计日志。</p>
    <label>账号<input autoFocus autoComplete="username" value={username} onChange={event => setUsername(event.target.value)} required /></label>
    <label>密码<input type="password" autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} required /></label>
    {error && <div className="admin-error">{error}</div>}<button className="fc-button fc-button--primary fc-button--large" disabled={loading}>{loading ? '正在验证…' : '安全登录'}</button>
  </form></main>;
}

function Status({ value }) { return <span className={`admin-status is-${value}`}>{value || '未知'}</span>; }

function MaintenanceAssistant({ status, analysis, plan, busy, onAnalyze, onPreview, onExecute }) {
  const [retentionDays, setRetentionDays] = useState(7);
  const formatBytes = value => new Intl.NumberFormat('zh-CN', { notation: 'compact', maximumFractionDigits: 1 }).format(Number(value || 0));
  const risks = status?.risks || [];
  return <><div className="admin-heading"><div><h1>AI 管理助手</h1><p>本地状态优先；AI 只解释脱敏摘要，维护动作始终需要你的确认。</p></div><Status value={busy ? '刷新中' : risks.length ? '需关注' : '正常'} /></div>
    <div className="maintenance-grid"><section className="maintenance-card maintenance-card--status"><div className="maintenance-card__title"><Activity size={17} /><div><strong>实时状态</strong><small>不会读取或发送用户文件</small></div></div><div className="maintenance-kpis"><span><small>可用磁盘</small><b>{status ? `${Math.round((status.disk?.free_ratio || 0) * 100)}%` : '—'}</b></span><span><small>运行任务</small><b>{status?.jobs?.active ?? '—'}</b></span><span><small>24h 失败</small><b>{status?.jobs?.failed_last_24h ?? '—'}</b></span></div>{risks.length ? <ul className="maintenance-risks">{risks.map(risk => <li key={risk.code}><ShieldAlert size={14} />{risk.message}</li>)}</ul> : <p className="maintenance-good"><CheckCircle2 size={15} />未发现需要立即处理的风险项。</p>}</section>
      <section className="maintenance-card"><div className="maintenance-card__title"><Sparkles size={17} /><div><strong>智能诊断</strong><small>先由本地规则归纳；配置 AI 后仅发送脱敏摘要</small></div></div><button className="fc-button fc-button--primary" onClick={onAnalyze} disabled={busy}><Bot size={15} />检查系统并生成建议</button>{analysis && <div className="maintenance-analysis"><strong>{analysis.ai_summary || analysis.summary}</strong>{analysis.next_steps?.length > 0 && <ol>{analysis.next_steps.map(step => <li key={step}>{step}</li>)}</ol>}</div>}</section></div>
      <section className="maintenance-card maintenance-card--actions"><div className="maintenance-card__title"><ShieldCheck size={17} /><div><strong>安全维护操作</strong><small>先预演影响范围，再确认执行；每次操作均记录审计日志</small></div></div><div className="maintenance-action-list"><div><RotateCcw size={17} /><span><strong>重试失败任务</strong><small>最多重试 20 个仍保留原始输入的失败任务。</small></span><button onClick={() => onPreview('retry_failed')} disabled={busy}>预演重试</button></div><div><Trash2 size={17} /><span><strong>清理历史任务</strong><small>仅清理已结束且超过保留期的任务和临时文件。</small></span><label>保留 <input type="number" min="1" max="365" value={retentionDays} onChange={event => setRetentionDays(event.target.value)} /> 天</label><button onClick={() => onPreview('cleanup_terminal', Number(retentionDays))} disabled={busy}>预演清理</button></div></div>
      {plan && <div className="maintenance-plan"><div><strong>等待确认：{plan.plan.description}</strong><small>影响 {plan.plan.count} 个任务；预计{plan.plan.action === 'cleanup_terminal' ? '释放' : '涉及'} {formatBytes(plan.plan.estimated_bytes)}B。确认令牌将在 5 分钟后失效。</small></div><button className="fc-button fc-button--primary" onClick={() => onExecute(plan.plan.action, plan.confirmation_token)} disabled={busy || !plan.plan.count}>确认执行</button></div>}</section></>;
}

export default function AdminApp() {
  const [session, setSession] = useState(null);
  const [tab, setTab] = useState('overview');
  const [overview, setOverview] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [events, setEvents] = useState([]);
  const [maintenanceStatus, setMaintenanceStatus] = useState(null);
  const [maintenanceAnalysis, setMaintenanceAnalysis] = useState(null);
  const [maintenancePlan, setMaintenancePlan] = useState(null);
  const [maintenanceBusy, setMaintenanceBusy] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async activeSession => {
    if (!activeSession?.csrf) return;
    setLoading(true); setError('');
    try {
      const [nextOverview, nextJobs, nextAudit, nextMaintenance] = await Promise.all([api('/api/v1/admin/overview'), api('/api/v1/admin/jobs?limit=100'), api('/api/v1/admin/audit?limit=50'), api('/api/v1/admin/maintenance/status')]);
      setOverview(nextOverview); setJobs(nextJobs.jobs || []); setEvents(nextAudit.events || []);
      setMaintenanceStatus(nextMaintenance);
    } catch (requestError) { setError(requestError.message); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { api('/api/v1/admin/auth/session').then(value => { setSession(value.authenticated ? value : null); if (value.authenticated) refresh(value); else setLoading(false); }).catch(() => setLoading(false)); }, [refresh]);
  const onAuthenticated = value => { setSession(value); refresh(value); };
  const act = async (path, options) => { try { await api(path, options, session.csrf); await refresh(session); } catch (requestError) { setError(requestError.message); } };
  const logout = async () => { await act('/api/v1/admin/auth/logout', { method: 'POST' }); setSession(null); setOverview(null); setJobs([]); };
  const analyzeMaintenance = async () => { setMaintenanceBusy(true); setError(''); try { const result = await api('/api/v1/admin/maintenance/analyze', { method: 'POST' }, session.csrf); setMaintenanceStatus(result.status); setMaintenanceAnalysis(result.diagnosis); } catch (requestError) { setError(requestError.message); } finally { setMaintenanceBusy(false); } };
  const previewMaintenance = async (action, retentionDays = 7) => { setMaintenanceBusy(true); setError(''); try { setMaintenancePlan(await api(`/api/v1/admin/maintenance/actions/${action}/preview`, { method: 'POST', body: JSON.stringify({ retention_days: retentionDays }) }, session.csrf)); } catch (requestError) { setError(requestError.message); } finally { setMaintenanceBusy(false); } };
  const executeMaintenance = async (action, confirmationToken) => { setMaintenanceBusy(true); setError(''); try { const result = await api(`/api/v1/admin/maintenance/actions/${action}/execute`, { method: 'POST', body: JSON.stringify({ confirmation_token: confirmationToken }) }, session.csrf); setMaintenanceStatus(result.status); setMaintenancePlan(null); await refresh(session); } catch (requestError) { setError(requestError.message); } finally { setMaintenanceBusy(false); } };

  if (!session) return <Login onAuthenticated={onAuthenticated} />;
  const statusCounts = overview?.jobs_by_status || {};
  return <main className="admin-shell"><AdminAtmosphere /><header className="admin-topbar"><div><span className="admin-topbar__mark"><ShieldCheck size={20} /></span><div><strong>FantasyCube 管理后台</strong><small>已登录：{session.username}</small></div></div><div><button className="fc-button fc-button--quiet" onClick={() => refresh(session)}><RefreshCw size={15} /> 刷新</button><button className="fc-button fc-button--quiet" onClick={logout}><LogOut size={15} /> 退出</button></div></header>
    <div className="admin-layout"><nav className="admin-nav" aria-label="管理员导航"><button className={tab === 'overview' ? 'is-active' : ''} onClick={() => setTab('overview')}><Activity size={17} />运行概览</button><button className={tab === 'assistant' ? 'is-active' : ''} onClick={() => setTab('assistant')}><Sparkles size={17} />AI 管理助手</button><button className={tab === 'jobs' ? 'is-active' : ''} onClick={() => setTab('jobs')}><FileClock size={17} />任务维护</button><button className={tab === 'audit' ? 'is-active' : ''} onClick={() => setTab('audit')}><ShieldCheck size={17} />审计记录</button><p>不会显示或下载用户文件内容。</p></nav>
      <section className="admin-content">{error && <div className="admin-error">{error}</div>}
        {tab === 'overview' && <><div className="admin-heading"><div><h1>运行概览</h1><p>服务与后台任务的当前状态。</p></div><Status value={loading ? '刷新中' : '正常'} /></div><div className="admin-metrics"><article><small>任务总数</small><strong>{overview?.jobs_total ?? '—'}</strong></article><article><small>运行中</small><strong>{overview?.active_jobs ?? '—'}</strong></article><article><small>磁盘可用</small><strong>{overview ? `${formatBytes(overview.disk?.free)}B` : '—'}</strong></article></div><div className="admin-panel"><h2>任务状态</h2><div className="admin-status-list">{Object.entries(statusCounts).map(([status, count]) => <span key={status}><Status value={status} /><b>{count}</b></span>) || '暂无任务'}</div></div><div className="admin-panel"><h2>处理能力</h2><div className="admin-capabilities">{Object.entries(overview?.capabilities || {}).filter(([, value]) => typeof value === 'boolean').map(([name, value]) => <span key={name} className={value ? 'is-ready' : 'is-off'}>{name}: {value ? '可用' : '不可用'}</span>)}</div></div></>}
        {tab === 'assistant' && <MaintenanceAssistant status={maintenanceStatus} analysis={maintenanceAnalysis} plan={maintenancePlan} busy={maintenanceBusy} onAnalyze={analyzeMaintenance} onPreview={previewMaintenance} onExecute={executeMaintenance} />}
        {tab === 'jobs' && <><div className="admin-heading"><div><h1>任务维护</h1><p>仅展示元数据；管理员无法下载任何用户任务产物。</p></div></div><div className="admin-table-wrap"><table><thead><tr><th>任务</th><th>类型</th><th>状态</th><th>进度</th><th>创建时间</th><th>维护操作</th></tr></thead><tbody>{jobs.map(job => <tr key={job.id}><td><strong>{job.original_name}</strong><small>{job.id}</small></td><td>{job.operation}</td><td><Status value={job.status} /></td><td>{job.progress || 0}%</td><td>{formatTime(job.created_at)}</td><td><div className="admin-actions">{['queued','launching','running','cancelling'].includes(job.status) && <button onClick={() => act(`/api/v1/admin/jobs/${job.id}/cancel`, { method: 'POST' })}><XCircle size={14} />取消</button>}<button className="is-danger" onClick={() => { if (window.confirm(`删除任务“${job.original_name}”及其临时文件？`)) act(`/api/v1/admin/jobs/${job.id}`, { method: 'DELETE' }); }}><Trash2 size={14} />清理</button></div></td></tr>)}</tbody></table>{!jobs.length && <p className="admin-empty">暂无任务记录。</p>}</div></>}
        {tab === 'audit' && <><div className="admin-heading"><div><h1>审计记录</h1><p>所有管理员认证和维护操作都会保留记录。</p></div></div><div className="admin-table-wrap"><table><thead><tr><th>时间</th><th>管理员</th><th>操作</th><th>目标</th><th>来源</th></tr></thead><tbody>{events.map(event => <tr key={event.id}><td>{formatTime(event.created_at)}</td><td>{event.username}</td><td>{event.action}</td><td>{event.target || '—'}</td><td>{event.remote_addr || '—'}</td></tr>)}</tbody></table>{!events.length && <p className="admin-empty">尚无管理员操作记录。</p>}</div></>}
      </section></div></main>;
}
