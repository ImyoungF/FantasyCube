# -*- coding: utf-8 -*-
"""Persistent background job storage and subprocess lifecycle management."""
from __future__ import annotations

import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from werkzeug.utils import secure_filename

from utils import APP_DATA_DIR

APP_DIR = Path(__file__).resolve().parent
def _secure_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass


def _secure_file(path: Path) -> None:
    try:
        path.chmod(0o600)
    except OSError:
        pass


JOB_ROOT = Path(os.environ.get("FANTASYCUBE_JOB_ROOT", str(APP_DATA_DIR / "jobs"))).expanduser()
_secure_mkdir(JOB_ROOT)
DB_PATH = Path(os.environ.get("FANTASYCUBE_JOB_DB", str(APP_DATA_DIR / "jobs.sqlite3"))).expanduser()
_secure_mkdir(DB_PATH.parent)

JOB_TIMEOUT_SECONDS = max(30, int(os.environ.get("FANTASYCUBE_JOB_TIMEOUT", "1800")))
JOB_RESULT_TTL_HOURS = max(1, int(os.environ.get("FANTASYCUBE_JOB_TTL_HOURS", "24")))
JOB_MEMORY_MB = max(256, int(os.environ.get("FANTASYCUBE_JOB_MEMORY_MB", "2048")))
JOB_HISTORY_LIMIT = max(10, int(os.environ.get("FANTASYCUBE_JOB_HISTORY_LIMIT", "200")))
MAX_CONCURRENT_JOBS = max(1, int(os.environ.get("FANTASYCUBE_MAX_CONCURRENT_JOBS", "2")))
MAX_PENDING_JOBS = max(1, int(os.environ.get("FANTASYCUBE_MAX_PENDING_JOBS", "100")))
JOB_STORAGE_LIMIT_MB = max(256, int(os.environ.get("FANTASYCUBE_JOB_STORAGE_LIMIT_MB", "4096")))
JOB_MIN_FREE_MB = max(64, int(os.environ.get("FANTASYCUBE_JOB_MIN_FREE_MB", "512")))
JOB_RECORD_RETENTION_DAYS = max(1, int(os.environ.get("FANTASYCUBE_JOB_RECORD_RETENTION_DAYS", "7")))
MAX_PENDING_JOBS_PER_OWNER = max(1, int(os.environ.get("FANTASYCUBE_MAX_PENDING_JOBS_PER_OWNER", "10")))
JOB_STORAGE_LIMIT_MB_PER_OWNER = max(64, int(os.environ.get("FANTASYCUBE_JOB_STORAGE_LIMIT_MB_PER_OWNER", "1024")))

_STATUS_TERMINAL = {"completed", "failed", "cancelled", "expired"}
_STATUS_ACTIVE = {"launching", "running", "cancelling"}
ALLOWED_OPERATIONS = {"ocr", "repair", "compress", "privacy_clean", "pdfa", "page_edit", "office_convert"}
OFFICE_EXTENSIONS = {".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf"}
_processes: dict[str, subprocess.Popen] = {}
_launching: set[str] = set()
_process_lock = threading.RLock()
_capacity_lock = threading.RLock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _worker_pid_alive(pid: int | None, job_id: str) -> bool:
    """Return True only when pid still looks like this job's worker process."""
    if not pid:
        return False
    try:
        import psutil
        process = psutil.Process(int(pid))
        if not process.is_running():
            return False
        command = " ".join(process.cmdline())
        return "job_worker.py" in command and job_id in command
    except Exception:
        try:
            os.kill(int(pid), 0)
            return True
        except (OSError, ValueError, TypeError):
            return False


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    _secure_file(DB_PATH)
    return conn


def init_job_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL DEFAULT 'legacy',
                operation TEXT NOT NULL,
                status TEXT NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                message TEXT NOT NULL DEFAULT '',
                original_name TEXT NOT NULL,
                output_name TEXT,
                input_path TEXT NOT NULL,
                output_path TEXT,
                params_json TEXT NOT NULL DEFAULT '{}',
                pid INTEGER,
                attempt INTEGER NOT NULL DEFAULT 1,
                parent_id TEXT,
                created_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT,
                expires_at TEXT,
                error_code TEXT,
                error_message TEXT,
                output_mime TEXT NOT NULL DEFAULT 'application/pdf',
                result_json TEXT NOT NULL DEFAULT '{}',
                FOREIGN KEY(parent_id) REFERENCES jobs(id) ON DELETE SET NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
        columns = {row[1] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
        if "owner_id" not in columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'legacy'")
        if "output_mime" not in columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN output_mime TEXT NOT NULL DEFAULT 'application/pdf'")
        if "result_json" not in columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN result_json TEXT NOT NULL DEFAULT '{}'")
        conn.execute("UPDATE jobs SET owner_id='legacy' WHERE owner_id IS NULL OR owner_id=''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_owner_created ON jobs(owner_id, created_at DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_owner_status ON jobs(owner_id, status)")
        # Multiple web processes may import this module. Only mark genuinely
        # stale workers as failed; live workers remain attached through SQLite.
        rows = conn.execute(
            """
            SELECT id, status, pid, started_at
            FROM jobs
            WHERE status IN ('launching', 'running', 'cancelling')
               OR (status='queued' AND pid IS NOT NULL)
            """
        ).fetchall()
        now = datetime.now(timezone.utc)
        expires_at = (now + timedelta(hours=JOB_RESULT_TTL_HOURS)).isoformat(timespec="seconds")
        for row in rows:
            if _worker_pid_alive(row["pid"], row["id"]):
                continue
            if row["status"] == "launching" and not row["pid"] and row["started_at"]:
                try:
                    started = datetime.fromisoformat(row["started_at"])
                    if (now - started).total_seconds() < 120:
                        continue
                except (TypeError, ValueError):
                    pass
            conn.execute(
                """
                UPDATE jobs
                SET status='failed', progress=0, finished_at=?, expires_at=?,
                    error_code='SERVER_RESTARTED',
                    error_message='服务重启或工作进程异常中断，请重试。', pid=NULL
                WHERE id=?
                """,
                (utc_now(), expires_at, row["id"]),
            )


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    data = dict(row)
    try:
        data["params"] = json.loads(data.pop("params_json") or "{}")
    except json.JSONDecodeError:
        data["params"] = {}
        data.pop("params_json", None)
    try:
        data["result"] = json.loads(data.pop("result_json") or "{}")
    except json.JSONDecodeError:
        data["result"] = {}
        data.pop("result_json", None)
    data["type"] = data.get("operation")
    data["download_ready"] = data.get("status") == "completed" and bool(data.get("output_path"))
    data.pop("owner_id", None)
    data.pop("input_path", None)
    data.pop("output_path", None)
    return data


def _normalize_owner_id(owner_id: str | None) -> str:
    value = str(owner_id or "legacy")
    if value == "legacy" or (len(value) == 64 and all(char in "0123456789abcdef" for char in value)):
        return value
    raise ValueError("invalid job owner")


def get_job(job_id: str, include_paths: bool = False, owner_id: str | None = None) -> dict[str, Any] | None:
    with _connect() as conn:
        if owner_id is None:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM jobs WHERE id=? AND owner_id=?",
                (job_id, _normalize_owner_id(owner_id)),
            ).fetchone()
    if row is None:
        return None
    if include_paths:
        data = dict(row)
        try:
            data["params"] = json.loads(data.get("params_json") or "{}")
        except json.JSONDecodeError:
            data["params"] = {}
        try:
            data["result"] = json.loads(data.get("result_json") or "{}")
        except json.JSONDecodeError:
            data["result"] = {}
        return data
    return _row_to_dict(row)


def list_jobs(limit: int = 50, owner_id: str | None = None) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), JOB_HISTORY_LIMIT))
    expire_jobs()
    with _connect() as conn:
        if owner_id is None:
            rows = conn.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE owner_id=? ORDER BY created_at DESC LIMIT ?",
                (_normalize_owner_id(owner_id), limit),
            ).fetchall()
    return [_row_to_dict(row) for row in rows]


def update_job(job_id: str, **fields: Any) -> None:
    allowed = {
        "status", "progress", "message", "output_name", "output_path", "pid",
        "started_at", "finished_at", "expires_at", "error_code", "error_message",
        "output_mime", "result_json",
    }
    payload = {k: v for k, v in fields.items() if k in allowed}
    if not payload:
        return
    if "progress" in payload:
        payload["progress"] = max(0, min(int(payload["progress"]), 100))
    columns = ", ".join(f"{key}=?" for key in payload)
    values = list(payload.values()) + [job_id]
    with _connect() as conn:
        conn.execute(f"UPDATE jobs SET {columns} WHERE id=?", values)  # nosec B608


def _upload_size(file_storage) -> int:
    """Return upload size without consuming the stream."""
    content_length = getattr(file_storage, "content_length", None)
    if content_length not in (None, 0):
        try:
            return max(0, int(content_length))
        except (TypeError, ValueError):
            pass
    stream = file_storage.stream
    try:
        position = stream.tell()
        stream.seek(0, os.SEEK_END)
        size = int(stream.tell())
        stream.seek(position)
        return max(0, size)
    except (AttributeError, OSError, ValueError):
        return 0


def _job_root_size() -> int:
    total = 0
    for base, _dirs, filenames in os.walk(JOB_ROOT):
        for filename in filenames:
            try:
                total += (Path(base) / filename).stat().st_size
            except OSError:
                continue
    return total


def _owner_job_root_size(conn: sqlite3.Connection, owner_id: str) -> int:
    rows = conn.execute("SELECT id FROM jobs WHERE owner_id=?", (owner_id,)).fetchall()
    total = 0
    for row in rows:
        job_dir = JOB_ROOT / row["id"]
        for base, _dirs, filenames in os.walk(job_dir):
            for filename in filenames:
                try:
                    total += (Path(base) / filename).stat().st_size
                except OSError:
                    continue
    return total


def _ensure_job_capacity(incoming_bytes: int = 0, owner_id: str | None = None) -> None:
    """Enforce global and per-owner queue, storage, and free-space limits."""
    incoming_bytes = max(0, int(incoming_bytes or 0))
    normalized_owner = _normalize_owner_id(owner_id)
    with _capacity_lock:
        expire_jobs()
        prune_job_history()
        with _connect() as conn:
            pending = int(
                conn.execute(
                    "SELECT COUNT(*) FROM jobs WHERE status NOT IN ('completed','failed','cancelled','expired')"
                ).fetchone()[0]
            )
            owner_pending = int(
                conn.execute(
                    "SELECT COUNT(*) FROM jobs WHERE owner_id=? AND status NOT IN ('completed','failed','cancelled','expired')",
                    (normalized_owner,),
                ).fetchone()[0]
            )
            owner_storage = _owner_job_root_size(conn, normalized_owner)
        if pending >= MAX_PENDING_JOBS:
            raise ValueError(f"后台任务队列已满（最多 {MAX_PENDING_JOBS} 个待处理任务）")
        if owner_pending >= MAX_PENDING_JOBS_PER_OWNER:
            raise ValueError(f"当前会话的任务队列已满（最多 {MAX_PENDING_JOBS_PER_OWNER} 个待处理任务）")

        storage_limit = JOB_STORAGE_LIMIT_MB * 1024 * 1024
        if _job_root_size() + incoming_bytes > storage_limit:
            raise ValueError(f"任务存储空间已达到上限（{JOB_STORAGE_LIMIT_MB} MiB）")
        owner_storage_limit = JOB_STORAGE_LIMIT_MB_PER_OWNER * 1024 * 1024
        if owner_storage + incoming_bytes > owner_storage_limit:
            raise ValueError(f"当前会话的任务存储已达到上限（{JOB_STORAGE_LIMIT_MB_PER_OWNER} MiB）")

        free_bytes = shutil.disk_usage(JOB_ROOT).free
        required_free = JOB_MIN_FREE_MB * 1024 * 1024 + incoming_bytes
        if free_bytes < required_free:
            raise ValueError(f"磁盘可用空间不足，至少需要保留 {JOB_MIN_FREE_MB} MiB")


def _secure_tree(root: Path) -> None:
    _secure_mkdir(root)
    for base, dirnames, filenames in os.walk(root):
        for dirname in dirnames:
            _secure_mkdir(Path(base) / dirname)
        for filename in filenames:
            _secure_file(Path(base) / filename)


def _validate_pdf_header(path: Path) -> None:
    with path.open("rb") as handle:
        header = handle.read(1024)
    if b"%PDF-" not in header:
        raise ValueError("上传内容不是有效的 PDF 文件")


def _save_upload(file_storage, destination: Path, *, require_pdf: bool = False, allowed_extensions: set[str] | None = None) -> str:
    original = secure_filename(file_storage.filename or "input") or "input"
    suffix = Path(original).suffix.lower()
    if require_pdf and suffix != ".pdf":
        original += ".pdf"
        suffix = ".pdf"
    if allowed_extensions is not None and suffix not in allowed_extensions:
        raise ValueError(f"不支持的文件格式：{suffix or '无扩展名'}")
    _secure_mkdir(destination.parent)
    file_storage.save(str(destination))
    _secure_file(destination)
    if require_pdf:
        _validate_pdf_header(destination)
    return original


def _insert_job(
    job_id: str,
    operation: str,
    original_name: str,
    input_path: Path,
    params: dict[str, Any],
    owner_id: str,
) -> dict[str, Any]:
    created_at = utc_now()
    normalized_owner = _normalize_owner_id(owner_id)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO jobs (
                id, owner_id, operation, status, progress, message, original_name,
                input_path, params_json, created_at
            ) VALUES (?, ?, ?, 'queued', 0, '等待处理', ?, ?, ?, ?)
            """,
            (job_id, normalized_owner, operation, original_name, str(input_path), json.dumps(params, ensure_ascii=False), created_at),
        )
    launch_job(job_id)
    return get_job(job_id, owner_id=normalized_owner)


def create_job(file_storage, operation: str, params: dict[str, Any], owner_id: str = "legacy") -> dict[str, Any]:
    if operation not in ALLOWED_OPERATIONS:
        raise ValueError("unsupported job operation")
    if operation == "page_edit":
        return create_multi_job([file_storage], operation, params, owner_id=owner_id)

    job_id = uuid.uuid4().hex
    job_dir = JOB_ROOT / job_id
    _ensure_job_capacity(_upload_size(file_storage), owner_id=owner_id)
    job_dir.mkdir(parents=True, exist_ok=False)
    _secure_mkdir(job_dir)
    try:
        if operation == "office_convert":
            original = secure_filename(file_storage.filename or "document") or "document"
            suffix = Path(original).suffix.lower()
            input_path = job_dir / f"input{suffix}"
            original = _save_upload(file_storage, input_path, allowed_extensions=OFFICE_EXTENSIONS)
        else:
            input_path = job_dir / "input.pdf"
            original = _save_upload(file_storage, input_path, require_pdf=True)
        return _insert_job(job_id, operation, original, input_path, params, owner_id)
    except Exception:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise


def create_multi_job(file_storages, operation: str, params: dict[str, Any], owner_id: str = "legacy") -> dict[str, Any]:
    if operation != "page_edit":
        raise ValueError("unsupported multi-file job operation")
    files = list(file_storages)
    if not files:
        raise ValueError("至少需要一个 PDF")
    _ensure_job_capacity(sum(_upload_size(storage) for storage in files), owner_id=owner_id)
    job_id = uuid.uuid4().hex
    job_dir = JOB_ROOT / job_id
    inputs_dir = job_dir / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=False)
    _secure_mkdir(job_dir)
    _secure_mkdir(inputs_dir)
    manifest = []
    try:
        for index, storage in enumerate(files):
            path = inputs_dir / f"{index:04d}.pdf"
            original = _save_upload(storage, path, require_pdf=True)
            manifest.append({"name": original, "path": str(path)})
        manifest_path = job_dir / "manifest.json"
        manifest_path.write_text(json.dumps({"files": manifest}, ensure_ascii=False, indent=2), encoding="utf-8")
        _secure_file(manifest_path)
        label = manifest[0]["name"] if len(manifest) == 1 else f"{len(manifest)} 个 PDF"
        return _insert_job(job_id, operation, label, manifest_path, params, owner_id)
    except Exception:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise


def _worker_command(job_id: str) -> list[str]:
    return [
        sys.executable,
        str(APP_DIR / "job_worker.py"),
        "--job-id", job_id,
        "--db", str(DB_PATH),
    ]


def _claim_job_for_launch(job_id: str) -> bool:
    """Atomically reserve one global worker slot and claim a queued job."""
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        active = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('launching', 'running', 'cancelling')"
        ).fetchone()[0]
        if active >= MAX_CONCURRENT_JOBS:
            conn.execute(
                "UPDATE jobs SET message='等待可用工作进程', pid=NULL WHERE id=? AND status='queued'",
                (job_id,),
            )
            return False
        cursor = conn.execute(
            """
            UPDATE jobs
            SET status='launching', progress=1, message='正在启动隔离工作进程',
                started_at=?, pid=NULL, error_code=NULL, error_message=NULL,
                finished_at=NULL, expires_at=NULL
            WHERE id=? AND status='queued' AND pid IS NULL
            """,
            (utc_now(), job_id),
        )
        return cursor.rowcount == 1


def launch_job(job_id: str) -> bool:
    job = get_job(job_id, include_paths=True)
    if not job:
        raise KeyError(job_id)
    if job["status"] != "queued":
        return False
    if not _claim_job_for_launch(job_id):
        return False

    job = get_job(job_id, include_paths=True)
    if not job:
        return False
    with _process_lock:
        _launching.add(job_id)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["FANTASYCUBE_JOB_ROOT"] = str(JOB_ROOT)
    kwargs: dict[str, Any] = {
        "cwd": str(APP_DIR),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True

    log_path = Path(job["input_path"]).parent / "worker.log"
    log_handle = log_path.open("ab")
    _secure_file(log_path)
    kwargs["stdout"] = log_handle
    kwargs["stderr"] = subprocess.STDOUT
    try:
        process = subprocess.Popen(_worker_command(job_id), **kwargs)
    except Exception:
        with _process_lock:
            _launching.discard(job_id)
        update_job(
            job_id,
            status="failed",
            progress=0,
            message="无法启动工作进程",
            finished_at=utc_now(),
            expires_at=result_expiry(),
            pid=None,
            error_code="WORKER_START_FAILED",
            error_message="无法启动隔离工作进程。",
        )
        raise
    finally:
        log_handle.close()

    # Cancellation may race with process creation. Never revive a cancelled job.
    with _connect() as conn:
        cursor = conn.execute(
            """
            UPDATE jobs
            SET pid=?, message='任务已提交'
            WHERE id=? AND status IN ('launching', 'running')
            """,
            (process.pid, job_id),
        )
    if cursor.rowcount != 1:
        _terminate_process(process)
        with _process_lock:
            _launching.discard(job_id)
        return False

    with _process_lock:
        _launching.discard(job_id)
        _processes[job_id] = process
    thread = threading.Thread(target=_monitor_process, args=(job_id, process), daemon=True)
    thread.start()
    return True


def launch_pending_jobs() -> None:
    """Fill globally available worker slots with the oldest queued tasks."""
    with _connect() as conn:
        active = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('launching', 'running', 'cancelling')"
        ).fetchone()[0]
        slots = max(0, MAX_CONCURRENT_JOBS - int(active))
        if slots <= 0:
            return
        rows = conn.execute(
            "SELECT id FROM jobs WHERE status='queued' AND pid IS NULL ORDER BY created_at ASC LIMIT ?",
            (slots,),
        ).fetchall()
    for row in rows:
        launch_job(row["id"])

def _terminate_windows_tree(pid: int) -> None:
    """Best-effort recursive termination for OCR/Office child processes on Windows."""
    try:
        import psutil

        parent = psutil.Process(int(pid))
        processes = parent.children(recursive=True)
        processes.append(parent)
        for item in reversed(processes):
            try:
                item.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        _gone, alive = psutil.wait_procs(processes, timeout=5)
        for item in alive:
            try:
                item.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        try:
            os.kill(int(pid), signal.SIGTERM)
        except Exception:
            pass


def _terminate_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            _terminate_windows_tree(process.pid)
        else:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=5)
    except Exception:
        try:
            if os.name == "nt":
                _terminate_windows_tree(process.pid)
            else:
                os.killpg(process.pid, signal.SIGKILL)
        except Exception:
            pass


def _monitor_process(job_id: str, process: subprocess.Popen) -> None:
    stop_reason = None
    started = time.monotonic()
    ps_process = None
    try:
        import psutil
        ps_process = psutil.Process(process.pid)
    except Exception:
        ps_process = None

    while process.poll() is None:
        if time.monotonic() - started > JOB_TIMEOUT_SECONDS:
            stop_reason = "timeout"
            _terminate_process(process)
            break
        if ps_process is not None:
            try:
                rss = ps_process.memory_info().rss
                for child in ps_process.children(recursive=True):
                    try:
                        rss += child.memory_info().rss
                    except Exception:
                        pass
                if rss > JOB_MEMORY_MB * 1024 * 1024:
                    stop_reason = "memory"
                    _terminate_process(process)
                    break
            except Exception:
                pass
        time.sleep(0.25)

    try:
        process.wait(timeout=5)
    except Exception:
        pass
    finally:
        with _process_lock:
            _processes.pop(job_id, None)

    job = get_job(job_id, include_paths=True)
    if job and job["status"] not in _STATUS_TERMINAL:
        if stop_reason == "timeout":
            update_job(
                job_id,
                status="failed",
                progress=0,
                message="任务超时",
                finished_at=utc_now(),
                expires_at=result_expiry(),
                pid=None,
                error_code="JOB_TIMEOUT",
                error_message=f"任务运行超过 {JOB_TIMEOUT_SECONDS} 秒，已终止。",
            )
        elif stop_reason == "memory":
            update_job(
                job_id,
                status="failed",
                progress=0,
                message="任务超过内存限制",
                finished_at=utc_now(),
                expires_at=result_expiry(),
                pid=None,
                error_code="JOB_MEMORY_LIMIT",
                error_message=f"任务内存使用超过 {JOB_MEMORY_MB} MiB，已终止。",
            )
        elif process.returncode != 0:
            update_job(
                job_id,
                status="failed",
                progress=0,
                message="任务异常结束",
                finished_at=utc_now(),
                expires_at=result_expiry(),
                pid=None,
                error_code="WORKER_EXITED",
                error_message=f"工作进程异常退出（代码 {process.returncode}）。",
            )
    launch_pending_jobs()


def cancel_job(job_id: str, owner_id: str | None = None) -> dict[str, Any] | None:
    job = get_job(job_id, include_paths=True, owner_id=owner_id)
    if not job:
        return None
    if job["status"] in _STATUS_TERMINAL:
        return get_job(job_id, owner_id=owner_id)

    update_job(job_id, status="cancelling", message="正在取消")
    with _process_lock:
        process = _processes.get(job_id)
    if process:
        _terminate_process(process)
    elif job.get("pid"):
        try:
            if os.name == "nt":
                _terminate_windows_tree(int(job["pid"]))
            else:
                os.killpg(int(job["pid"]), signal.SIGTERM)
        except Exception:
            pass
    update_job(
        job_id,
        status="cancelled",
        progress=0,
        message="已取消",
        finished_at=utc_now(),
        expires_at=result_expiry(),
        pid=None,
        error_code="JOB_CANCELLED",
        error_message="任务由用户取消。",
    )
    return get_job(job_id, owner_id=owner_id)


def retry_job(job_id: str, owner_id: str | None = None) -> dict[str, Any] | None:
    old = get_job(job_id, include_paths=True, owner_id=owner_id)
    if not old:
        return None
    if old["operation"] not in ALLOWED_OPERATIONS:
        raise ValueError("unsupported job operation")
    if old["status"] not in {"failed", "cancelled", "expired"}:
        raise ValueError("only failed, cancelled, or expired jobs can be retried")
    source = Path(old["input_path"])
    if not source.exists():
        raise FileNotFoundError("原始输入已被清理，无法重试")

    new_id = uuid.uuid4().hex
    job_dir = JOB_ROOT / new_id
    _ensure_job_capacity(source.stat().st_size if source.is_file() else 0, owner_id=old["owner_id"])
    job_dir.mkdir(parents=True, exist_ok=False)
    _secure_mkdir(job_dir)
    old_job_dir = source.parent
    if source.name == "manifest.json":
        shutil.copytree(old_job_dir / "inputs", job_dir / "inputs")
        _secure_tree(job_dir / "inputs")
        manifest = json.loads(source.read_text(encoding="utf-8"))
        for index, item in enumerate(manifest.get("files", [])):
            item["path"] = str(job_dir / "inputs" / f"{index:04d}.pdf")
        new_input = job_dir / "manifest.json"
        new_input.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        _secure_file(new_input)
    else:
        new_input = job_dir / source.name
        shutil.copy2(source, new_input)
        _secure_file(new_input)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO jobs (
                id, owner_id, operation, status, progress, message, original_name,
                input_path, params_json, attempt, parent_id, created_at
            ) VALUES (?, ?, ?, 'queued', 0, '等待处理', ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id, old["owner_id"], old["operation"], old["original_name"], str(new_input),
                old["params_json"], int(old.get("attempt") or 1) + 1, job_id, utc_now(),
            ),
        )
    launch_job(new_id)
    return get_job(new_id, owner_id=old["owner_id"])


def delete_job(job_id: str, owner_id: str | None = None) -> bool:
    job = get_job(job_id, include_paths=True, owner_id=owner_id)
    if not job:
        return False
    if job["status"] not in _STATUS_TERMINAL:
        cancel_job(job_id, owner_id=owner_id)
    with _connect() as conn:
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    shutil.rmtree(JOB_ROOT / job_id, ignore_errors=True)
    return True


def expire_jobs() -> None:
    now = datetime.now(timezone.utc)
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, status, expires_at FROM jobs WHERE expires_at IS NOT NULL AND status != 'expired'"
        ).fetchall()
        for row in rows:
            try:
                expiry = datetime.fromisoformat(row["expires_at"])
            except (ValueError, TypeError):
                continue
            if expiry <= now:
                shutil.rmtree(JOB_ROOT / row["id"], ignore_errors=True)
                conn.execute(
                    """UPDATE jobs SET status='expired', progress=100, message='任务文件已按隐私策略清理',
                       output_path=NULL, pid=NULL WHERE id=?""",
                    (row["id"],),
                )


def prune_job_history() -> int:
    """Delete old terminal records and keep history bounded."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=JOB_RECORD_RETENTION_DAYS)).isoformat(timespec="seconds")
    with _connect() as conn:
        stale_rows = conn.execute(
            """
            SELECT id FROM jobs
            WHERE status IN ('completed','failed','cancelled','expired')
              AND COALESCE(finished_at, created_at) < ?
            """,
            (cutoff,),
        ).fetchall()
        overflow_rows = conn.execute(
            """
            SELECT id FROM jobs
            WHERE status IN ('completed','failed','cancelled','expired')
            ORDER BY created_at DESC
            LIMIT -1 OFFSET ?
            """,
            (JOB_HISTORY_LIMIT,),
        ).fetchall()
        job_ids = {row["id"] for row in (*stale_rows, *overflow_rows)}
        if job_ids:
            conn.executemany("DELETE FROM jobs WHERE id=?", ((job_id,) for job_id in job_ids))
    for job_id in job_ids:
        shutil.rmtree(JOB_ROOT / job_id, ignore_errors=True)
    return len(job_ids)


def result_expiry() -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=JOB_RESULT_TTL_HOURS)).isoformat(timespec="seconds")


init_job_db()
prune_job_history()


def _maintenance_loop() -> None:
    while True:
        try:
            expire_jobs()
            prune_job_history()
            launch_pending_jobs()
        except Exception:
            pass
        time.sleep(300)


_maintenance_thread = threading.Thread(target=_maintenance_loop, daemon=True)
_maintenance_thread.start()
launch_pending_jobs()
