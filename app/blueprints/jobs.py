# -*- coding: utf-8 -*-
"""Background task API for OCR, repair, workflows, privacy, PDF/A and Office conversion."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import tempfile
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file

from job_store import (
    cancel_job,
    create_job,
    create_multi_job,
    delete_job,
    get_job,
    list_jobs,
    retry_job,
)
from utils import get_files
from job_operations import capabilities as extended_capabilities, inspect_privacy_pdf

jobs_bp = Blueprint("jobs", __name__)


def _bool_form(name: str, default: bool) -> bool:
    raw = request.form.get(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _int_form(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(request.form.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def _create(operation: str, params: dict):
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    if len(files) != 1:
        return jsonify({"error": "该任务一次只支持一个输入文件"}), 400
    try:
        job = create_job(files[0], operation, params)
        return jsonify(job), 202
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "无法创建任务"}), 500


@jobs_bp.route("/api/v1/jobs/ocr", methods=["POST"])
def create_ocr_job():
    output_type = request.form.get("outputType", "pdf").lower()
    if output_type not in {"pdf", "pdfa"}:
        output_type = "pdf"
    params = {
        "languages": request.form.get("languages", "chi_sim+eng"),
        "deskew": _bool_form("deskew", True),
        "rotate_pages": _bool_form("rotatePages", True),
        "skip_text": _bool_form("skipText", True),
        "output_type": output_type,
        "dpi": _int_form("dpi", 250, 150, 350),
        "jobs": _int_form("jobs", 2, 1, 4),
        "optimize": _int_form("optimize", 1, 0, 3),
        "page_timeout": _int_form("pageTimeout", 180, 10, 600),
    }
    return _create("ocr", params)


@jobs_bp.route("/api/v1/jobs/repair", methods=["POST"])
def create_repair_job():
    params = {
        "linearize": _bool_form("linearize", True),
    }
    return _create("repair", params)


@jobs_bp.route("/api/v1/jobs/compress", methods=["POST"])
def create_compress_job():
    profile = request.form.get("profile", "smart").strip().lower()
    if profile not in {"lossless", "smart", "balanced", "strong"}:
        profile = "smart"
    try:
        quality_floor = float(request.form.get("qualityFloor", request.form.get("quality_floor", 99.0)))
    except (TypeError, ValueError):
        quality_floor = 99.0
    params = {
        "profile": profile,
        "quality_floor": max(90.0, min(quality_floor, 100.0)),
        "timeout": _int_form("timeout", 900, 60, 1800),
    }
    return _create("compress", params)



def _json_form(name: str, default):
    raw = request.form.get(name)
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{name} 不是有效 JSON") from exc


@jobs_bp.route("/api/v1/jobs/workflow", methods=["POST"])
def create_workflow_job():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    try:
        steps = _json_form("steps", [])
        if not isinstance(steps, list) or not steps:
            return jsonify({"error": "工作流至少需要一个步骤"}), 400
        job = create_multi_job(files, "workflow", {"steps": steps})
        return jsonify(job), 202
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "无法创建批量工作流任务"}), 500


@jobs_bp.route("/api/v1/jobs/privacy-clean", methods=["POST"])
def create_privacy_clean_job():
    params = {
        "metadata": _bool_form("metadata", True),
        "annotations": _bool_form("annotations", True),
        "links": _bool_form("links", False),
        "forms": _bool_form("forms", True),
        "attachments": _bool_form("attachments", True),
        "javascript": _bool_form("javascript", True),
        "layers": _bool_form("layers", True),
    }
    return _create("privacy_clean", params)


@jobs_bp.route("/api/v1/jobs/pdfa", methods=["POST"])
def create_pdfa_job():
    level = request.form.get("level", "2b").lower()
    if level not in {"1b", "2b", "3b"}:
        level = "2b"
    return _create("pdfa", {"level": level, "timeout": _int_form("timeout", 600, 60, 1800)})


@jobs_bp.route("/api/v1/jobs/page-edit", methods=["POST"])
def create_page_edit_job():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    try:
        plan = _json_form("plan", [])
        if not isinstance(plan, list) or not plan:
            return jsonify({"error": "页面编辑计划为空"}), 400
        job = create_multi_job(files, "page_edit", {"plan": plan})
        return jsonify(job), 202
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "无法创建页面编辑任务"}), 500


@jobs_bp.route("/api/v1/jobs/office-convert", methods=["POST"])
def create_office_convert_job():
    return _create("office_convert", {"timeout": _int_form("timeout", 300, 30, 1200)})


@jobs_bp.route("/api/v1/privacy/inspect", methods=["POST"])
def inspect_privacy():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    if len(files) != 1:
        return jsonify({"error": "一次只能检查一个 PDF"}), 400
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
            temp_path = Path(handle.name)
            files[0].save(handle)
        return jsonify(inspect_privacy_pdf(temp_path))
    except Exception as exc:
        return jsonify({"error": f"无法检查 PDF：{exc}"}), 400
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


@jobs_bp.route("/api/v1/jobs", methods=["POST"])
def create_job_generic():
    """Create a background job using the shared job protocol.

    Multipart fields:
      - operation or type: ocr | repair | compress | workflow | privacy_clean | pdfa | page_edit | office_convert
      - fileInput: one PDF/Office file, or multiple PDFs for workflow/page_edit
      - operation-specific options
    """
    operation = (request.form.get("operation") or request.form.get("type") or "").strip().lower()
    if operation == "ocr":
        return create_ocr_job()
    if operation == "repair":
        return create_repair_job()
    if operation == "compress":
        return create_compress_job()
    if operation == "privacy_clean":
        return create_privacy_clean_job()
    if operation == "pdfa":
        return create_pdfa_job()
    if operation == "office_convert":
        return create_office_convert_job()
    if operation == "workflow":
        return create_workflow_job()
    if operation == "page_edit":
        return create_page_edit_job()
    return jsonify({"error": "unsupported operation"}), 400


@jobs_bp.route("/api/v1/jobs", methods=["GET"])
def get_jobs():
    try:
        limit = int(request.args.get("limit", 50))
    except ValueError:
        limit = 50
    return jsonify({"jobs": list_jobs(limit)})


@jobs_bp.route("/api/v1/jobs/capabilities", methods=["GET"])
def job_capabilities():
    tesseract = shutil.which("tesseract")
    payload = {
        "ocrmypdf": importlib.util.find_spec("ocrmypdf") is not None,
        "pikepdf": importlib.util.find_spec("pikepdf") is not None,
        "tesseract": bool(tesseract),
        "tesseract_path": tesseract,
        "ocr_available": bool(tesseract) or importlib.util.find_spec("ocrmypdf") is not None,
        "repair_available": importlib.util.find_spec("fitz") is not None,
        "job_timeout_seconds": max(30, int(os.environ.get("FANTASYCUBE_JOB_TIMEOUT", "1800"))),
        "result_ttl_hours": max(1, int(os.environ.get("FANTASYCUBE_JOB_TTL_HOURS", "24"))),
    }
    payload.update(extended_capabilities())
    payload["pdfa_available"] = bool(payload.get("ghostscript") and payload.get("pdfa_icc"))
    payload["pdfa_validation_available"] = bool(payload.get("verapdf"))
    payload["office_available"] = bool(payload.get("libreoffice"))
    return jsonify(payload)


@jobs_bp.route("/api/v1/jobs/<job_id>", methods=["GET"])
def get_job_route(job_id: str):
    job = get_job(job_id)
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify(job)


@jobs_bp.route("/api/v1/jobs/<job_id>/cancel", methods=["POST"])
def cancel_job_route(job_id: str):
    job = cancel_job(job_id)
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify(job)


@jobs_bp.route("/api/v1/jobs/<job_id>/retry", methods=["POST"])
def retry_job_route(job_id: str):
    try:
        job = retry_job(job_id)
    except (ValueError, FileNotFoundError) as exc:
        return jsonify({"error": str(exc)}), 409
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify(job), 202


@jobs_bp.route("/api/v1/jobs/<job_id>/download", methods=["GET"])
def download_job(job_id: str):
    job = get_job(job_id, include_paths=True)
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    if job["status"] != "completed" or not job.get("output_path"):
        return jsonify({"error": "任务结果尚不可下载"}), 409
    output = Path(job["output_path"])
    if not output.exists():
        return jsonify({"error": "任务结果已被清理"}), 410
    return send_file(
        str(output),
        mimetype=job.get("output_mime") or "application/octet-stream",
        as_attachment=True,
        download_name=job.get("output_name") or "output.pdf",
        conditional=True,
    )


@jobs_bp.route("/api/v1/jobs/<job_id>", methods=["DELETE"])
def delete_job_route(job_id: str):
    if not delete_job(job_id):
        return jsonify({"error": "任务不存在"}), 404
    return jsonify({"ok": True})
