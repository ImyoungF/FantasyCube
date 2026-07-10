# -*- coding: utf-8 -*-
"""Background task API for isolated PDF operations."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file

from job_operations import capabilities as extended_capabilities
from job_operations import inspect_privacy_pdf
from job_store import cancel_job, create_job, create_multi_job, delete_job, get_job, list_jobs, retry_job
from utils import current_owner_id, get_files, internal_error

jobs_bp = Blueprint("jobs", __name__)
MAX_JSON_FORM_BYTES = 1 * 1024 * 1024
MAX_WORKFLOW_STEPS = 50
MAX_PAGE_EDIT_ITEMS = 5_000
JOB_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _bool_form(name: str, default: bool) -> bool:
    raw = request.form.get(name)
    return default if raw is None else str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _int_form(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(request.form.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def _valid_job_id(job_id: str) -> bool:
    return bool(JOB_ID_PATTERN.fullmatch(job_id or ""))


def _create(operation: str, params: dict):
    kind = "office" if operation == "office_convert" else "pdf"
    files, error, status = get_files(kind=kind, max_files=1)
    if error:
        return _error(error, status)
    try:
        return jsonify(create_job(files[0], operation, params, owner_id=current_owner_id())), 202
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to create job")


@jobs_bp.route("/api/v1/jobs/ocr", methods=["POST"])
def create_ocr_job():
    output_type = request.form.get("outputType", "pdf").lower()
    if output_type not in {"pdf", "pdfa"}:
        return _error("invalid OCR output type")
    languages = request.form.get("languages", "chi_sim+eng")
    if len(languages) > 200:
        return _error("OCR language list is too long")
    return _create(
        "ocr",
        {
            "languages": languages,
            "deskew": _bool_form("deskew", True),
            "rotate_pages": _bool_form("rotatePages", True),
            "skip_text": _bool_form("skipText", True),
            "output_type": output_type,
            "dpi": _int_form("dpi", 250, 150, 350),
            "jobs": _int_form("jobs", 2, 1, 4),
            "optimize": _int_form("optimize", 1, 0, 3),
            "page_timeout": _int_form("pageTimeout", 180, 10, 600),
        },
    )


@jobs_bp.route("/api/v1/jobs/repair", methods=["POST"])
def create_repair_job():
    return _create("repair", {"linearize": _bool_form("linearize", True)})


@jobs_bp.route("/api/v1/jobs/compress", methods=["POST"])
def create_compress_job():
    profile = request.form.get("profile", "smart").strip().lower()
    if profile not in {"lossless", "smart", "balanced", "strong"}:
        return _error("invalid compression profile")
    try:
        quality_floor = float(request.form.get("qualityFloor", request.form.get("quality_floor", 99.0)))
    except (TypeError, ValueError):
        return _error("invalid quality floor")
    if not 90 <= quality_floor <= 100:
        return _error("quality floor must be between 90 and 100")
    return _create(
        "compress",
        {
            "profile": profile,
            "quality_floor": quality_floor,
            "timeout": _int_form("timeout", 900, 60, 1800),
        },
    )


def _json_form(name: str, default):
    raw = request.form.get(name)
    if not raw:
        return default
    if len(raw.encode("utf-8")) > MAX_JSON_FORM_BYTES:
        raise ValueError(f"{name} is too large")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{name} is not valid JSON") from exc


def _validate_workflow_steps(steps) -> list[dict]:
    if not isinstance(steps, list) or not steps:
        raise ValueError("workflow requires at least one step")
    if len(steps) > MAX_WORKFLOW_STEPS:
        raise ValueError(f"workflow supports at most {MAX_WORKFLOW_STEPS} steps")
    allowed = {"rotate", "remove_blanks", "page_numbers", "watermark", "privacy_clean", "compress"}
    for step in steps:
        if not isinstance(step, dict) or str(step.get("type", "")) not in allowed:
            raise ValueError("workflow contains an unsupported step")
        if "params" in step and not isinstance(step["params"], dict):
            raise ValueError("workflow step parameters must be objects")
    return steps


@jobs_bp.route("/api/v1/jobs/workflow", methods=["POST"])
def create_workflow_job():
    files, error, status = get_files()
    if error:
        return _error(error, status)
    try:
        steps = _validate_workflow_steps(_json_form("steps", []))
        return jsonify(create_multi_job(files, "workflow", {"steps": steps}, owner_id=current_owner_id())), 202
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to create workflow job")


@jobs_bp.route("/api/v1/jobs/privacy-clean", methods=["POST"])
def create_privacy_clean_job():
    return _create(
        "privacy_clean",
        {
            "metadata": _bool_form("metadata", True),
            "annotations": _bool_form("annotations", True),
            "links": _bool_form("links", False),
            "forms": _bool_form("forms", True),
            "attachments": _bool_form("attachments", True),
            "javascript": _bool_form("javascript", True),
            "layers": _bool_form("layers", True),
        },
    )


@jobs_bp.route("/api/v1/jobs/pdfa", methods=["POST"])
def create_pdfa_job():
    level = request.form.get("level", "2b").lower()
    if level not in {"1b", "2b", "3b"}:
        return _error("invalid PDF/A level")
    return _create("pdfa", {"level": level, "timeout": _int_form("timeout", 600, 60, 1800)})


def _validate_page_plan(plan) -> list[dict]:
    if not isinstance(plan, list) or not plan:
        raise ValueError("page edit plan is empty")
    if len(plan) > MAX_PAGE_EDIT_ITEMS:
        raise ValueError(f"page edit plan supports at most {MAX_PAGE_EDIT_ITEMS} pages")
    for item in plan:
        if not isinstance(item, dict):
            raise ValueError("page edit entries must be objects")
        if item.get("blank") and not isinstance(item.get("blank"), dict):
            raise ValueError("blank page options must be an object")
        if "crop" in item and item["crop"] is not None and not isinstance(item["crop"], dict):
            raise ValueError("crop options must be an object")
    return plan


@jobs_bp.route("/api/v1/jobs/page-edit", methods=["POST"])
def create_page_edit_job():
    files, error, status = get_files()
    if error:
        return _error(error, status)
    try:
        plan = _validate_page_plan(_json_form("plan", []))
        return jsonify(create_multi_job(files, "page_edit", {"plan": plan}, owner_id=current_owner_id())), 202
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to create page edit job")


@jobs_bp.route("/api/v1/jobs/office-convert", methods=["POST"])
def create_office_convert_job():
    return _create("office_convert", {"timeout": _int_form("timeout", 300, 30, 1200)})


@jobs_bp.route("/api/v1/privacy/inspect", methods=["POST"])
def inspect_privacy():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
            temp_path = Path(handle.name)
            files[0].save(handle)
        return jsonify(inspect_privacy_pdf(temp_path))
    except Exception:
        return internal_error("unable to inspect PDF")
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


@jobs_bp.route("/api/v1/jobs", methods=["POST"])
def create_job_generic():
    operation = (request.form.get("operation") or request.form.get("type") or "").strip().lower()
    handlers = {
        "ocr": create_ocr_job,
        "repair": create_repair_job,
        "compress": create_compress_job,
        "privacy_clean": create_privacy_clean_job,
        "pdfa": create_pdfa_job,
        "office_convert": create_office_convert_job,
        "workflow": create_workflow_job,
        "page_edit": create_page_edit_job,
    }
    handler = handlers.get(operation)
    return handler() if handler else _error("unsupported operation")


@jobs_bp.route("/api/v1/jobs", methods=["GET"])
def get_jobs():
    try:
        limit = max(1, min(int(request.args.get("limit", 50)), 200))
    except ValueError:
        return _error("invalid limit")
    return jsonify({"jobs": list_jobs(limit, owner_id=current_owner_id())})


@jobs_bp.route("/api/v1/jobs/capabilities", methods=["GET"])
def job_capabilities():
    tesseract = shutil.which("tesseract")
    payload = {
        "ocrmypdf": importlib.util.find_spec("ocrmypdf") is not None,
        "pikepdf": importlib.util.find_spec("pikepdf") is not None,
        "tesseract": bool(tesseract),
        "tesseract_path": Path(tesseract).name if tesseract else None,
        "ocr_available": bool(tesseract) or importlib.util.find_spec("ocrmypdf") is not None,
        "repair_available": importlib.util.find_spec("fitz") is not None,
        "job_timeout_seconds": max(30, int(os.environ.get("FANTASYCUBE_JOB_TIMEOUT", "1800"))),
        "result_ttl_hours": max(1, int(os.environ.get("FANTASYCUBE_JOB_TTL_HOURS", "24"))),
        "record_retention_days": max(1, int(os.environ.get("FANTASYCUBE_JOB_RECORD_RETENTION_DAYS", "7"))),
        "server_processing": os.environ.get("FANTASYCUBE_PUBLIC_MODE", "0").strip().lower() in {"1", "true", "yes", "on"},
        "anonymous_session_isolation": True,
    }
    extended = extended_capabilities()
    for key in ("libreoffice", "ghostscript", "verapdf"):
        extended[key] = Path(extended[key]).name if extended.get(key) else None
    if extended.get("pdfa_icc"):
        extended["pdfa_icc"] = Path(extended["pdfa_icc"]).name
    payload.update(extended)
    payload["pdfa_available"] = bool(payload.get("ghostscript") and payload.get("pdfa_icc"))
    payload["pdfa_validation_available"] = bool(payload.get("verapdf"))
    payload["office_available"] = bool(payload.get("libreoffice"))
    return jsonify(payload)


@jobs_bp.route("/api/v1/jobs/<job_id>", methods=["GET"])
def get_job_route(job_id: str):
    if not _valid_job_id(job_id):
        return _error("job not found", 404)
    job = get_job(job_id, owner_id=current_owner_id())
    return jsonify(job) if job else _error("job not found", 404)


@jobs_bp.route("/api/v1/jobs/<job_id>/cancel", methods=["POST"])
def cancel_job_route(job_id: str):
    if not _valid_job_id(job_id):
        return _error("job not found", 404)
    job = cancel_job(job_id, owner_id=current_owner_id())
    return jsonify(job) if job else _error("job not found", 404)


@jobs_bp.route("/api/v1/jobs/<job_id>/retry", methods=["POST"])
def retry_job_route(job_id: str):
    if not _valid_job_id(job_id):
        return _error("job not found", 404)
    try:
        job = retry_job(job_id, owner_id=current_owner_id())
    except (ValueError, FileNotFoundError) as exc:
        return _error(str(exc), 409)
    return (jsonify(job), 202) if job else _error("job not found", 404)


@jobs_bp.route("/api/v1/jobs/<job_id>/download", methods=["GET"])
def download_job(job_id: str):
    if not _valid_job_id(job_id):
        return _error("job not found", 404)
    job = get_job(job_id, include_paths=True, owner_id=current_owner_id())
    if not job:
        return _error("job not found", 404)
    if job["status"] != "completed" or not job.get("output_path"):
        return _error("job result is not ready", 409)
    output = Path(job["output_path"]).resolve()
    job_dir = Path(job["input_path"]).resolve().parent
    if not output.is_relative_to(job_dir):
        return _error("invalid job output path", 500)
    if not output.is_file():
        return _error("job result has expired", 410)
    return send_file(
        output,
        mimetype=job.get("output_mime") or "application/octet-stream",
        as_attachment=True,
        download_name=job.get("output_name") or "output.pdf",
        conditional=True,
    )


@jobs_bp.route("/api/v1/jobs/<job_id>", methods=["DELETE"])
def delete_job_route(job_id: str):
    if not _valid_job_id(job_id) or not delete_job(job_id, owner_id=current_owner_id()):
        return _error("job not found", 404)
    return jsonify({"ok": True})
