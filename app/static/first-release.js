(() => {
  'use strict';

  const API = '';
  const ACTIVE = new Set(['queued', 'launching', 'running', 'cancelling']);
  const TERMINAL = new Set(['completed', 'failed', 'cancelled', 'expired']);
  const STATUS = {
    queued: '排队中',
    launching: '启动中',
    running: '处理中',
    cancelling: '正在取消',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消',
    expired: '已过期',
  };
  const OPERATION = { ocr: 'OCR 文字识别', repair: 'PDF 修复' };

  const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;',
  }[char]));

  async function requestJson(url, options = {}) {
    const response = await fetch(url, options);
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload.error || payload.error_message || `请求失败 (${response.status})`);
    }
    return payload;
  }

  function formatDate(value) {
    if (!value) return '—';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
  }

  function createShell() {
    const launcher = document.createElement('button');
    launcher.id = 'fc-first-release-launcher';
    launcher.type = 'button';
    launcher.textContent = '任务中心';
    launcher.setAttribute('aria-label', '打开 OCR、PDF 修复与任务中心');

    const overlay = document.createElement('div');
    overlay.id = 'fc-first-release-overlay';
    overlay.hidden = true;
    overlay.innerHTML = `
      <section class="fc-job-modal" role="dialog" aria-modal="true" aria-labelledby="fc-job-title">
        <header class="fc-job-header">
          <div>
            <h2 id="fc-job-title">第一版任务中心</h2>
            <p>隔离执行 OCR 与 PDF 修复，支持进度、取消、重试和自动清理。</p>
          </div>
          <button class="fc-icon-button" type="button" data-action="close" aria-label="关闭">×</button>
        </header>

        <div class="fc-job-grid">
          <form id="fc-job-form" class="fc-job-create">
            <h3>创建任务</h3>
            <label>
              任务类型
              <select name="operation" id="fc-operation">
                <option value="ocr">OCR 文字识别</option>
                <option value="repair">PDF 修复</option>
              </select>
            </label>

            <label class="fc-file-label">
              PDF 文件
              <input name="fileInput" id="fc-job-file" type="file" accept="application/pdf,.pdf" required>
            </label>

            <div id="fc-ocr-options">
              <label>
                OCR 语言
                <input name="languages" value="chi_sim+eng" autocomplete="off">
              </label>
              <label>
                输出格式
                <select name="outputType">
                  <option value="pdf">可搜索 PDF</option>
                  <option value="pdfa">PDF/A（需要 OCRmyPDF）</option>
                </select>
              </label>
              <div class="fc-checks">
                <label><input type="checkbox" name="deskew" checked> 自动纠偏</label>
                <label><input type="checkbox" name="rotatePages" checked> 自动旋转</label>
                <label><input type="checkbox" name="skipText" checked> 跳过已有文字页</label>
              </div>
            </div>

            <div id="fc-repair-options" hidden>
              <div class="fc-checks">
                <label><input type="checkbox" name="linearize" checked> 优化网页快速打开</label>
              </div>
            </div>

            <div id="fc-capability-note" class="fc-note">正在检测服务端处理引擎…</div>
            <button class="fc-primary" type="submit">创建任务</button>
            <div id="fc-form-error" class="fc-error" hidden></div>
          </form>

          <section class="fc-job-history">
            <div class="fc-history-title">
              <h3>任务记录</h3>
              <button class="fc-secondary" type="button" data-action="refresh">刷新</button>
            </div>
            <div id="fc-job-list" class="fc-job-list">
              <div class="fc-empty">正在加载…</div>
            </div>
          </section>
        </div>
      </section>
    `;

    document.body.append(launcher, overlay);
    return { launcher, overlay };
  }

  function renderJobs(container, jobs) {
    if (!jobs.length) {
      container.innerHTML = '<div class="fc-empty">还没有任务。</div>';
      return;
    }

    container.innerHTML = jobs.map((job) => {
      const active = ACTIVE.has(job.status);
      const retryable = ['failed', 'cancelled'].includes(job.status);
      const error = job.error_message
        ? `<div class="fc-job-error">${escapeHtml(job.error_message)}</div>`
        : '';
      const progress = Math.max(0, Math.min(Number(job.progress || 0), 100));
      return `
        <article class="fc-job-card" data-job-id="${escapeHtml(job.id)}">
          <div class="fc-job-main">
            <div class="fc-job-row">
              <strong>${escapeHtml(OPERATION[job.operation] || job.operation)}</strong>
              <span class="fc-status fc-status-${escapeHtml(job.status)}">${escapeHtml(STATUS[job.status] || job.status)}</span>
              <span class="fc-progress-text">${progress}%</span>
            </div>
            <div class="fc-job-name">${escapeHtml(job.original_name)}</div>
            <div class="fc-job-message">${escapeHtml(job.message || '—')} · ${escapeHtml(formatDate(job.created_at))}</div>
            <div class="fc-progress"><span style="width:${progress}%"></span></div>
            ${error}
          </div>
          <div class="fc-job-actions">
            ${job.download_ready ? `<a class="fc-secondary" href="${API}/api/v1/jobs/${encodeURIComponent(job.id)}/download">下载</a>` : ''}
            ${active ? '<button class="fc-danger" type="button" data-action="cancel">取消</button>' : ''}
            ${retryable ? '<button class="fc-secondary" type="button" data-action="retry">重试</button>' : ''}
            ${TERMINAL.has(job.status) ? '<button class="fc-danger-ghost" type="button" data-action="delete">删除</button>' : ''}
          </div>
        </article>
      `;
    }).join('');
  }

  function initialize() {
    if (document.documentElement.dataset.fcTasks === 'react') return;

    const { launcher, overlay } = createShell();
    const form = overlay.querySelector('#fc-job-form');
    const operation = overlay.querySelector('#fc-operation');
    const ocrOptions = overlay.querySelector('#fc-ocr-options');
    const repairOptions = overlay.querySelector('#fc-repair-options');
    const list = overlay.querySelector('#fc-job-list');
    const note = overlay.querySelector('#fc-capability-note');
    const errorBox = overlay.querySelector('#fc-form-error');
    let timer = null;
    let loading = false;

    function setOperation() {
      const isOcr = operation.value === 'ocr';
      ocrOptions.hidden = !isOcr;
      repairOptions.hidden = isOcr;
    }

    async function loadCapabilities() {
      try {
        const capabilities = await requestJson(`${API}/api/v1/jobs/capabilities`, { cache: 'no-store' });
        if (!capabilities.ocr_available) {
          note.textContent = '未检测到 OCR 引擎。请安装 Tesseract；推荐安装 OCRmyPDF。PDF 修复仍可使用。';
          note.classList.add('fc-note-warning');
        } else if (!capabilities.ocrmypdf) {
          note.textContent = 'OCR 将使用 Tesseract 回退模式；安装 OCRmyPDF 可获得 PDF/A、纠偏和更好的版式保留。';
        } else {
          note.textContent = `OCRmyPDF 已可用；任务超时 ${capabilities.job_timeout_seconds} 秒，结果保存 ${capabilities.result_ttl_hours} 小时。`;
        }
      } catch (error) {
        note.textContent = `能力检测失败：${error.message}`;
        note.classList.add('fc-note-warning');
      }
    }

    async function loadJobs() {
      if (loading) return;
      loading = true;
      try {
        const payload = await requestJson(`${API}/api/v1/jobs?limit=50`, { cache: 'no-store' });
        renderJobs(list, payload.jobs || []);
      } catch (error) {
        list.innerHTML = `<div class="fc-error">${escapeHtml(error.message)}</div>`;
      } finally {
        loading = false;
      }
    }

    function open() {
      overlay.hidden = false;
      document.body.classList.add('fc-job-open');
      loadCapabilities();
      loadJobs();
      timer = window.setInterval(loadJobs, 2000);
    }

    function close() {
      overlay.hidden = true;
      document.body.classList.remove('fc-job-open');
      if (timer) window.clearInterval(timer);
      timer = null;
    }

    launcher.addEventListener('click', open);
    operation.addEventListener('change', setOperation);
    overlay.addEventListener('click', async (event) => {
      if (event.target === overlay || event.target.closest('[data-action="close"]')) {
        close();
        return;
      }

      const actionElement = event.target.closest('[data-action]');
      if (!actionElement) return;
      const action = actionElement.dataset.action;
      if (action === 'refresh') {
        loadJobs();
        return;
      }

      const card = actionElement.closest('[data-job-id]');
      if (!card) return;
      const jobId = card.dataset.jobId;
      actionElement.disabled = true;
      try {
        if (action === 'cancel') {
          await requestJson(`${API}/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' });
        } else if (action === 'retry') {
          await requestJson(`${API}/api/v1/jobs/${encodeURIComponent(jobId)}/retry`, { method: 'POST' });
        } else if (action === 'delete') {
          await requestJson(`${API}/api/v1/jobs/${encodeURIComponent(jobId)}`, { method: 'DELETE' });
        }
        await loadJobs();
      } catch (error) {
        window.alert(error.message);
      } finally {
        actionElement.disabled = false;
      }
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const submit = form.querySelector('[type="submit"]');
      const file = form.querySelector('#fc-job-file').files[0];
      if (!file) return;

      errorBox.hidden = true;
      submit.disabled = true;
      submit.textContent = '正在提交…';
      try {
        const body = new FormData();
        body.append('operation', operation.value);
        body.append('fileInput', file);
        if (operation.value === 'ocr') {
          body.append('languages', form.elements.languages.value);
          body.append('outputType', form.elements.outputType.value);
          body.append('deskew', String(form.elements.deskew.checked));
          body.append('rotatePages', String(form.elements.rotatePages.checked));
          body.append('skipText', String(form.elements.skipText.checked));
        } else {
          body.append('linearize', String(form.elements.linearize.checked));
        }
        await requestJson(`${API}/api/v1/jobs`, { method: 'POST', body });
        form.querySelector('#fc-job-file').value = '';
        await loadJobs();
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.hidden = false;
      } finally {
        submit.disabled = false;
        submit.textContent = '创建任务';
      }
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !overlay.hidden) close();
    });
    setOperation();
  }

  window.setTimeout(initialize, 900);
})();
