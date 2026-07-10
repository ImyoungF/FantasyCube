import { apiFetch } from './apiFetch';
import { downloadBlob } from './downloadBlob';
const API = '';

async function parseJson(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || data.error_message || `请求失败 (${response.status})`);
  }
  return data;
}

function appendParams(body, params) {
  Object.entries(params || {}).forEach(([key, value]) => {
    const serialized = typeof value === 'object' && value !== null ? JSON.stringify(value) : String(value);
    body.append(key, serialized);
  });
}

export async function createJob(operation, file, params = {}) {
  const body = new FormData();
  body.append('fileInput', file);
  appendParams(body, params);
  const response = await apiFetch(`${API}/api/v1/jobs/${operation}`, { method: 'POST', body });
  return parseJson(response);
}

export async function createMultiJob(operation, files, params = {}) {
  const body = new FormData();
  files.forEach(file => body.append('fileInput', file));
  appendParams(body, params);
  const response = await apiFetch(`${API}/api/v1/jobs/${operation}`, { method: 'POST', body });
  return parseJson(response);
}

export async function inspectPrivacy(file) {
  const body = new FormData();
  body.append('fileInput', file);
  const response = await apiFetch(`${API}/api/v1/privacy/inspect`, { method: 'POST', body });
  return parseJson(response);
}

export async function fetchJobs(limit = 50) {
  const response = await apiFetch(`${API}/api/v1/jobs?limit=${limit}`, { cache: 'no-store' });
  return parseJson(response);
}

export async function fetchJob(jobId) {
  const response = await apiFetch(`${API}/api/v1/jobs/${jobId}`, { cache: 'no-store' });
  return parseJson(response);
}

export async function cancelJob(jobId) {
  const response = await apiFetch(`${API}/api/v1/jobs/${jobId}/cancel`, { method: 'POST' });
  return parseJson(response);
}

export async function retryJob(jobId) {
  const response = await apiFetch(`${API}/api/v1/jobs/${jobId}/retry`, { method: 'POST' });
  return parseJson(response);
}

export async function deleteJob(jobId) {
  const response = await apiFetch(`${API}/api/v1/jobs/${jobId}`, { method: 'DELETE' });
  return parseJson(response);
}

export async function fetchCapabilities() {
  const response = await apiFetch(`${API}/api/v1/jobs/capabilities`, { cache: 'no-store' });
  return parseJson(response);
}

export async function downloadJob(jobId) {
  const response = await apiFetch(`${API}/api/v1/jobs/${jobId}/download`, { cache: 'no-store' });
  if (!response.ok) return parseJson(response);
  const blob = await response.blob();
  downloadBlob(blob, 'fantasycube-result.pdf', response);
  return true;
}
