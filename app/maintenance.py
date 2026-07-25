# -*- coding: utf-8 -*-
"""Safe, local-only maintenance facts and allow-listed actions.

This module deliberately never returns job file paths, document names, raw worker
logs, or owner identifiers.  The web layer may pass its compact summaries to an
AI provider, but all facts and mutations remain local and deterministic.
"""
from __future__ import annotations

import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from job_operations import capabilities
from job_store import (
    JOB_ROOT,
    _path_size,
    cancel_job,
    delete_job,
    get_job,
    list_jobs_admin,
    retry_job,
)

TERMINAL = {"completed", "failed", "cancelled", "expired"}
MAX_ACTION_JOBS = 20


def _parse_time(value: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _job_size(job_id: str) -> int:
    """Measure only a UUID-shaped directory below the configured job root."""
    if len(job_id) != 32 or any(char not in "0123456789abcdef" for char in job_id):
        return 0
    return _path_size(Path(JOB_ROOT) / job_id)


def status_snapshot() -> dict[str, Any]:
    """Return a small, privacy-safe health snapshot for the admin console."""
    jobs = list_jobs_admin(limit=200)
    usage = shutil.disk_usage(JOB_ROOT)
    now = datetime.now(timezone.utc)
    recent = [job for job in jobs if (created := _parse_time(job.get("created_at"))) and now - created <= timedelta(hours=24)]
    failures: dict[str, int] = {}
    for job in recent:
        if job.get("status") == "failed":
            code = str(job.get("error_code") or "UNKNOWN")[:80]
            failures[code] = failures.get(code, 0) + 1
    by_status: dict[str, int] = {}
    for job in jobs:
        status = str(job.get("status") or "unknown")
        by_status[status] = by_status.get(status, 0) + 1
    free_ratio = usage.free / usage.total if usage.total else 0
    risks: list[dict[str, str]] = []
    if free_ratio < 0.15:
        risks.append({"level": "warning", "code": "LOW_DISK", "message": "任务存储所在磁盘可用空间低于 15%。"})
    if by_status.get("failed", 0):
        risks.append({"level": "warning", "code": "FAILED_JOBS", "message": f"当前保留 {by_status['failed']} 个失败任务。"})
    unavailable = [name for name, ready in capabilities().items() if isinstance(ready, bool) and not ready]
    if unavailable:
        risks.append({"level": "info", "code": "OPTIONAL_CAPABILITIES", "message": "部分可选处理能力当前不可用。"})
    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "disk": {"total": usage.total, "used": usage.used, "free": usage.free, "free_ratio": round(free_ratio, 4)},
        "jobs": {"total": len(jobs), "by_status": by_status, "active": sum(by_status.get(key, 0) for key in ("launching", "running", "cancelling")), "last_24h": len(recent), "failed_last_24h": sum(failures.values())},
        "failure_groups": [{"code": code, "count": count} for code, count in sorted(failures.items(), key=lambda item: (-item[1], item[0]))[:5]],
        "capabilities": capabilities(),
        "risks": risks,
    }


def local_diagnosis(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Give an immediate deterministic diagnosis without spending model tokens."""
    findings: list[str] = []
    next_steps: list[str] = []
    if snapshot["disk"]["free_ratio"] < 0.15:
        findings.append("任务存储磁盘空间偏低。")
        next_steps.append("先预演清理已结束的历史任务，确认影响范围后再执行。")
    if snapshot["jobs"]["failed_last_24h"]:
        findings.append(f"过去 24 小时有 {snapshot['jobs']['failed_last_24h']} 个失败任务。")
        next_steps.append("查看失败类别；仅对仍保留原始输入的失败任务进行重试。")
    if snapshot["jobs"]["active"]:
        findings.append(f"当前有 {snapshot['jobs']['active']} 个任务正在处理或取消中。")
    unavailable = [name for name, ready in snapshot["capabilities"].items() if isinstance(ready, bool) and not ready]
    if unavailable:
        findings.append("部分可选处理能力不可用：" + "、".join(unavailable[:4]) + "。")
        next_steps.append("确认对应本机依赖或可选组件的安装状态。")
    if not findings:
        findings.append("未发现需要立即处理的风险项。")
    return {"summary": " ".join(findings), "findings": findings, "next_steps": next_steps}


def preview_action(action: str, *, retention_days: int = 7) -> dict[str, Any]:
    """Return an exact, bounded target list before a destructive action is allowed."""
    retention_days = max(1, min(int(retention_days), 365))
    now = datetime.now(timezone.utc)
    jobs = list_jobs_admin(limit=200)
    if action == "retry_failed":
        candidates = [job for job in jobs if job.get("status") == "failed"][:MAX_ACTION_JOBS]
        eligible = []
        for job in candidates:
            internal = get_job(job["id"], include_paths=True)
            if internal and Path(internal["input_path"]).is_file():
                eligible.append(job)
        return {"action": action, "job_ids": [job["id"] for job in eligible], "count": len(eligible), "estimated_bytes": sum(_job_size(job["id"]) for job in eligible), "description": "重试最多 20 个仍保留原始输入的失败任务。"}
    if action == "cleanup_terminal":
        cutoff = now - timedelta(days=retention_days)
        candidates = []
        for job in jobs:
            finished = _parse_time(job.get("finished_at") or job.get("created_at"))
            if job.get("status") in TERMINAL and finished and finished < cutoff:
                candidates.append(job)
        candidates = candidates[:MAX_ACTION_JOBS]
        return {"action": action, "job_ids": [job["id"] for job in candidates], "count": len(candidates), "estimated_bytes": sum(_job_size(job["id"]) for job in candidates), "retention_days": retention_days, "description": f"清理已结束且超过 {retention_days} 天的任务及其临时文件。"}
    raise ValueError("unsupported maintenance action")


def execute_action(plan: dict[str, Any]) -> dict[str, Any]:
    """Execute only a previously previewed, bounded plan and report outcomes."""
    action = str(plan.get("action") or "")
    job_ids = [job_id for job_id in plan.get("job_ids", []) if isinstance(job_id, str)][:MAX_ACTION_JOBS]
    succeeded: list[str] = []
    skipped = 0
    for job_id in job_ids:
        try:
            if action == "retry_failed":
                if retry_job(job_id):
                    succeeded.append(job_id)
                else:
                    skipped += 1
            elif action == "cleanup_terminal":
                job = get_job(job_id, include_paths=True)
                if job and job.get("status") in TERMINAL and delete_job(job_id):
                    succeeded.append(job_id)
                else:
                    skipped += 1
            else:
                raise ValueError("unsupported maintenance action")
        except (FileNotFoundError, ValueError, OSError):
            skipped += 1
    return {"action": action, "requested": len(job_ids), "completed": len(succeeded), "skipped": skipped, "estimated_bytes": int(plan.get("estimated_bytes") or 0), "status": status_snapshot()}
