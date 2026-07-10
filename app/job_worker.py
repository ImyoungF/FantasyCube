# -*- coding: utf-8 -*-
"""Worker entry point for isolated OCR and PDF repair jobs."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import socket
import sqlite3
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from job_operations import compress_job, office_convert_job, page_edit_job, pdfa_job, privacy_clean_job, workflow_job


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def update(db_path: str, job_id: str, **fields: Any) -> None:
    allowed = {
        "status", "progress", "message", "output_name", "output_path", "pid",
        "started_at", "finished_at", "expires_at", "error_code", "error_message",
        "output_mime", "result_json",
    }
    payload = {key: value for key, value in fields.items() if key in allowed}
    if "progress" in payload:
        payload["progress"] = max(0, min(int(payload["progress"]), 100))
    if not payload:
        return
    columns = ", ".join(f"{key}=?" for key in payload)
    with connect(db_path) as conn:
        conn.execute(
            f"UPDATE jobs SET {columns} WHERE id=?",  # nosec B608
            [*payload.values(), job_id],
        )


def load_job(db_path: str, job_id: str) -> dict[str, Any]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        raise KeyError(job_id)
    data = dict(row)
    data["params"] = json.loads(data.get("params_json") or "{}")
    return data


def claim_job(db_path: str, job_id: str) -> bool:
    """Atomically transition one launcher-owned job into the running state."""
    with connect(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE jobs
            SET status='running', progress=3, message='工作进程已启动',
                started_at=?, pid=?, error_code=NULL, error_message=NULL
            WHERE id=? AND status='launching'
            """,
            (utc_now(), os.getpid(), job_id),
        )
        return cursor.rowcount == 1


def apply_resource_limits() -> None:
    """Best-effort POSIX limits. Windows still benefits from process separation and timeout."""
    if os.name == "nt":
        return
    try:
        import resource
        cpu_seconds = max(30, int(os.environ.get("FANTASYCUBE_JOB_CPU_SECONDS", "1200")))
        max_output_mb = max(32, int(os.environ.get("FANTASYCUBE_JOB_MAX_OUTPUT_MB", "1024")))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        resource.setrlimit(resource.RLIMIT_FSIZE, (max_output_mb * 1024 * 1024, max_output_mb * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:
        pass


def disable_python_network() -> None:
    """Block network sockets in this Python worker; external native tools are not a full sandbox."""
    if os.environ.get("FANTASYCUBE_JOB_ALLOW_NETWORK", "0") == "1":
        return

    original_socket = socket.socket

    class GuardedSocket(original_socket):
        def __init__(self, family=socket.AF_INET, *args, **kwargs):
            if family not in {getattr(socket, "AF_UNIX", object())}:
                raise OSError("network access is disabled for PDF workers")
            super().__init__(family, *args, **kwargs)

    socket.socket = GuardedSocket

    def blocked(*_args, **_kwargs):
        raise OSError("network access is disabled for PDF workers")

    socket.create_connection = blocked


def output_path_for(job: dict[str, Any], suffix: str) -> Path:
    folder = Path(job["input_path"]).parent
    return folder / f"output{suffix}"


def repair_pdf(db_path: str, job: dict[str, Any]) -> tuple[Path, str, str]:
    input_path = Path(job["input_path"])
    output_path = output_path_for(job, ".pdf")
    params = job["params"]
    linearize = bool(params.get("linearize", True))
    update(db_path, job["id"], progress=15, message="正在检查 PDF 结构")

    if importlib.util.find_spec("pikepdf"):
        import pikepdf
        update(db_path, job["id"], progress=35, message="正在重建对象和交叉引用表")
        with pikepdf.open(str(input_path), suppress_warnings=True) as pdf:
            save_args = {
                "compress_streams": True,
                "recompress_flate": True,
                "linearize": linearize,
            }
            try:
                save_args["object_stream_mode"] = pikepdf.ObjectStreamMode.generate
            except Exception:
                pass
            pdf.save(str(output_path), **save_args)
        engine = "pikepdf/qpdf"
    else:
        import fitz
        update(db_path, job["id"], progress=35, message="正在清理无效对象")
        doc = fitz.open(str(input_path))
        try:
            if doc.needs_pass:
                raise ValueError("加密 PDF 请先解密后再修复")
            doc.save(
                str(output_path),
                garbage=4,
                clean=True,
                deflate=True,
                deflate_images=True,
                deflate_fonts=True,
                linear=False,
            )
        finally:
            doc.close()
        engine = "PyMuPDF fallback（该引擎不支持线性化）" if linearize else "PyMuPDF fallback"

    update(db_path, job["id"], progress=90, message="正在验证修复结果")
    import fitz
    check = fitz.open(str(output_path))
    try:
        page_count = check.page_count
    finally:
        check.close()
    if page_count < 1:
        raise ValueError("修复后的 PDF 没有页面")
    name = f"repaired_{Path(job['original_name']).stem}.pdf"
    return output_path, name, f"修复完成，共 {page_count} 页（{engine}）"


def _tesseract_available() -> bool:
    return bool(shutil.which("tesseract"))


def _normalize_languages(raw: Any) -> str:
    value = str(raw or "chi_sim+eng").strip().replace(",", "+")
    allowed = []
    for part in value.split("+"):
        token = "".join(ch for ch in part if ch.isalnum() or ch in {"_", "-"})
        if token:
            allowed.append(token)
    return "+".join(allowed) or "eng"


def ocr_with_ocrmypdf(db_path: str, job: dict[str, Any], output_path: Path) -> str:
    import ocrmypdf
    params = job["params"]
    language = _normalize_languages(params.get("languages"))
    output_type = str(params.get("output_type", "pdf")).lower()
    if output_type not in {"pdf", "pdfa"}:
        output_type = "pdf"
    update(db_path, job["id"], progress=20, message="OCRmyPDF 正在分析页面")
    kwargs = {
        "language": language.split("+"),
        "deskew": bool(params.get("deskew", True)),
        "rotate_pages": bool(params.get("rotate_pages", True)),
        "skip_text": bool(params.get("skip_text", True)),
        "output_type": output_type,
        "progress_bar": False,
        "jobs": max(1, min(int(params.get("jobs", 2)), 4)),
        "optimize": max(0, min(int(params.get("optimize", 1)), 3)),
        "tesseract_timeout": max(10, min(int(params.get("page_timeout", 180)), 600)),
    }
    ocrmypdf.ocr(str(job["input_path"]), str(output_path), **kwargs)
    return "OCRmyPDF"


def ocr_with_tesseract_fallback(db_path: str, job: dict[str, Any], output_path: Path) -> str:
    if not _tesseract_available():
        raise RuntimeError(
            "未找到 OCRmyPDF 或 Tesseract。请安装 Tesseract，并运行 pip install ocrmypdf 以获得最佳结果。"
        )
    import fitz
    import pypdfium2 as pdfium
    import pytesseract
    from pypdf import PdfReader, PdfWriter

    params = job["params"]
    if str(params.get("output_type", "pdf")).lower() == "pdfa":
        raise RuntimeError("基础 Tesseract 回退模式不支持 PDF/A，请安装 OCRmyPDF。")
    language = _normalize_languages(params.get("languages"))
    dpi = max(150, min(int(params.get("dpi", 250)), 350))
    skip_text = bool(params.get("skip_text", True))
    source_bytes = Path(job["input_path"]).read_bytes()
    source_reader = PdfReader(str(job["input_path"]))
    text_doc = fitz.open(stream=source_bytes, filetype="pdf")
    pdf = pdfium.PdfDocument(source_bytes)
    writer = PdfWriter()
    try:
        total = len(pdf)
        if total < 1:
            raise ValueError("PDF 没有页面")
        for index in range(total):
            percent = 15 + int((index / total) * 75)
            update(db_path, job["id"], progress=percent, message=f"正在识别第 {index + 1}/{total} 页")
            if skip_text and text_doc[index].get_text("text").strip():
                writer.add_page(source_reader.pages[index])
                continue
            page = pdf[index]
            bitmap = page.render(scale=dpi / 72.0)
            image = bitmap.to_pil().convert("RGB")
            ocr_pdf = pytesseract.image_to_pdf_or_hocr(image, extension="pdf", lang=language)
            ocr_reader = PdfReader(__import__("io").BytesIO(ocr_pdf))
            writer.add_page(ocr_reader.pages[0])
            try:
                bitmap.close()
            except Exception:
                pass
        with output_path.open("wb") as handle:
            writer.write(handle)
    finally:
        text_doc.close()
        try:
            pdf.close()
        except Exception:
            pass
    return "Tesseract fallback（扫描页会被栅格化）"


def ocr_pdf(db_path: str, job: dict[str, Any]) -> tuple[Path, str, str]:
    output_path = output_path_for(job, ".pdf")
    update(db_path, job["id"], progress=8, message="正在准备 OCR")
    if importlib.util.find_spec("ocrmypdf"):
        engine = ocr_with_ocrmypdf(db_path, job, output_path)
    else:
        engine = ocr_with_tesseract_fallback(db_path, job, output_path)
    update(db_path, job["id"], progress=92, message="正在验证可搜索 PDF")
    import fitz
    doc = fitz.open(str(output_path))
    try:
        pages = doc.page_count
    finally:
        doc.close()
    name = f"ocr_{Path(job['original_name']).stem}.pdf"
    return output_path, name, f"OCR 完成，共 {pages} 页（{engine}）"


def public_job_error(exc: Exception) -> tuple[str, str]:
    """Return a stable error code and a path-free message for the UI."""
    if isinstance(exc, FileNotFoundError):
        return "INPUT_MISSING", "任务所需文件不存在或已被清理。"
    if isinstance(exc, PermissionError):
        return "PERMISSION_DENIED", "任务无法访问所需文件。"
    if isinstance(exc, ValueError):
        return "INVALID_INPUT", "输入文件或任务参数无效。"
    if isinstance(exc, TimeoutError):
        return "ENGINE_TIMEOUT", "处理引擎响应超时，请重试。"
    if isinstance(exc, RuntimeError):
        return "ENGINE_FAILED", "处理引擎无法完成任务，请确认所需组件已安装。"
    return "INTERNAL_ERROR", "处理失败，请重试；详细信息已写入本机任务日志。"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--db", required=True)
    args = parser.parse_args()

    try:
        os.umask(0o077)
    except (AttributeError, OSError):
        pass
    apply_resource_limits()
    disable_python_network()
    if not claim_job(args.db, args.job_id):
        # The job was cancelled, deleted, or claimed by another worker.
        return 0
    job = load_job(args.db, args.job_id)

    try:
        result = {}
        output_mime = "application/pdf"
        if job["operation"] == "ocr":
            output_path, output_name, message = ocr_pdf(args.db, job)
        elif job["operation"] == "repair":
            output_path, output_name, message = repair_pdf(args.db, job)
        else:
            handlers = {
                "workflow": workflow_job,
                "compress": compress_job,
                "privacy_clean": privacy_clean_job,
                "pdfa": pdfa_job,
                "page_edit": page_edit_job,
                "office_convert": office_convert_job,
            }
            handler = handlers.get(job["operation"])
            if handler is None:
                raise ValueError(f"unsupported operation: {job['operation']}")
            def report(**fields):
                update(args.db, args.job_id, **fields)
            output_path, output_name, output_mime, message, result = handler(job, report)

        ttl_hours = max(1, int(os.environ.get("FANTASYCUBE_JOB_TTL_HOURS", "24")))
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=ttl_hours)).isoformat(timespec="seconds")
        try:
            Path(output_path).chmod(0o600)
        except OSError:
            pass
        update(
            args.db,
            args.job_id,
            status="completed",
            progress=100,
            message=message,
            output_path=str(output_path),
            output_name=output_name,
            output_mime=output_mime,
            result_json=json.dumps(result, ensure_ascii=False),
            finished_at=utc_now(),
            expires_at=expires_at,
            pid=None,
        )
        return 0
    except Exception as exc:
        traceback.print_exc()
        error_code, error_message = public_job_error(exc)
        update(
            args.db,
            args.job_id,
            status="failed",
            progress=0,
            message="处理失败",
            finished_at=utc_now(),
            expires_at=(datetime.now(timezone.utc) + timedelta(hours=max(1, int(os.environ.get("FANTASYCUBE_JOB_TTL_HOURS", "24"))))).isoformat(timespec="seconds"),
            pid=None,
            error_code=error_code,
            error_message=error_message,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
