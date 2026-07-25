# -*- coding: utf-8 -*-
"""Administrator-only maintenance APIs. Never exposes task file paths or downloads."""
from __future__ import annotations

import secrets
import shutil
import time

from flask import Blueprint, jsonify, request, session

from admin_auth import audit, authenticate, current_admin, establish_admin_session, list_audit_events, require_admin
from blueprints.assistant import maintenance_reply
from job_operations import capabilities
from job_store import admin_job_summary, cancel_job, delete_job, list_jobs_admin
from maintenance import execute_action, local_diagnosis, preview_action, status_snapshot

admin_bp = Blueprint("admin", __name__)


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


@admin_bp.route("/api/v1/admin/auth/login", methods=["POST"])
def login():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("JSON object required")
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if not authenticate(username, password):
        return _error("用户名或密码错误，或登录尝试过于频繁", 401)
    csrf = establish_admin_session(username)
    audit(username, "login")
    return jsonify({"authenticated": True, "username": username, "csrf": csrf})


@admin_bp.route("/api/v1/admin/auth/session", methods=["GET"])
def auth_session():
    username = current_admin()
    return jsonify({"authenticated": bool(username), "username": username, "csrf": session.get("admin_csrf", "") if username else ""})


@admin_bp.route("/api/v1/admin/auth/logout", methods=["POST"])
@require_admin(csrf=True)
def logout():
    username = current_admin()
    audit(username, "logout")
    session.pop("admin_username", None)
    session.pop("admin_csrf", None)
    return jsonify({"ok": True})


@admin_bp.route("/api/v1/admin/overview", methods=["GET"])
@require_admin()
def overview():
    usage = shutil.disk_usage("/")
    payload = admin_job_summary()
    payload["disk"] = {"total": usage.total, "used": usage.used, "free": usage.free}
    payload["capabilities"] = capabilities()
    return jsonify(payload)


@admin_bp.route("/api/v1/admin/jobs", methods=["GET"])
@require_admin()
def jobs():
    try:
        limit = int(request.args.get("limit", 100))
    except ValueError:
        return _error("invalid limit")
    return jsonify({"jobs": list_jobs_admin(limit=limit, status=request.args.get("status"))})


@admin_bp.route("/api/v1/admin/jobs/<job_id>/cancel", methods=["POST"])
@require_admin(csrf=True)
def cancel(job_id: str):
    job = cancel_job(job_id)
    if not job:
        return _error("job not found", 404)
    audit(current_admin(), "cancel_job", job_id)
    return jsonify(job)


@admin_bp.route("/api/v1/admin/jobs/<job_id>", methods=["DELETE"])
@require_admin(csrf=True)
def remove(job_id: str):
    if not delete_job(job_id):
        return _error("job not found", 404)
    audit(current_admin(), "delete_job", job_id)
    return jsonify({"ok": True})


@admin_bp.route("/api/v1/admin/audit", methods=["GET"])
@require_admin()
def audit_log():
    try:
        limit = int(request.args.get("limit", 100))
    except ValueError:
        return _error("invalid limit")
    return jsonify({"events": list_audit_events(limit)})


def _maintenance_plans() -> dict[str, dict]:
    """Keep short-lived confirmation plans inside the authenticated session."""
    plans = session.get("maintenance_plans")
    return plans if isinstance(plans, dict) else {}


@admin_bp.route("/api/v1/admin/maintenance/status", methods=["GET"])
@require_admin()
def maintenance_status():
    return jsonify(status_snapshot())


@admin_bp.route("/api/v1/admin/maintenance/analyze", methods=["POST"])
@require_admin(csrf=True)
def maintenance_analyze():
    """Return local, explainable diagnosis; the client can request AI wording later."""
    snapshot = status_snapshot()
    diagnosis = local_diagnosis(snapshot)
    ai_summary = maintenance_reply(snapshot, diagnosis)
    if ai_summary:
        diagnosis["ai_summary"] = ai_summary
    audit(current_admin(), "maintenance_analyze", detail="local diagnosis")
    return jsonify({"source": "ai" if ai_summary else "local_rules", "status": snapshot, "diagnosis": diagnosis})


@admin_bp.route("/api/v1/admin/maintenance/actions/<action>/preview", methods=["POST"])
@require_admin(csrf=True)
def maintenance_preview(action: str):
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return _error("JSON object required")
    try:
        plan = preview_action(action, retention_days=body.get("retention_days", 7))
    except (TypeError, ValueError):
        return _error("unsupported maintenance action")
    token = secrets.token_urlsafe(24)
    # Keep one compact plan in the signed session cookie.  A new preview always
    # supersedes the prior one, which also prevents confirmation-cookie growth.
    session["maintenance_plans"] = {token: {**plan, "created_at": time.time()}}
    audit(current_admin(), "maintenance_preview", action, f"count={plan['count']}")
    return jsonify({"confirmation_token": token, "expires_in": 300, "plan": plan})


@admin_bp.route("/api/v1/admin/maintenance/actions/<action>/execute", methods=["POST"])
@require_admin(csrf=True)
def maintenance_execute(action: str):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return _error("JSON object required")
    token = str(body.get("confirmation_token") or "")
    plans = _maintenance_plans()
    plan = plans.pop(token, None)
    session["maintenance_plans"] = plans
    if not isinstance(plan, dict) or plan.get("action") != action:
        return _error("confirmation required", 409)
    if time.time() - float(plan.get("created_at") or 0) > 300:
        return _error("confirmation expired; preview again", 409)
    result = execute_action(plan)
    audit(current_admin(), f"maintenance_{action}", action, f"completed={result['completed']};skipped={result['skipped']}")
    return jsonify(result)
