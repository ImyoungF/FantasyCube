# -*- coding: utf-8 -*-
"""System routes: health, local message board, static files, and API docs."""
from __future__ import annotations

import hmac
import html
import os
import sqlite3
from pathlib import Path

from flask import Blueprint, abort, jsonify, request, send_from_directory

from utils import APP_DATA_DIR, internal_error, supplied_bearer_token

system_bp = Blueprint("system", __name__)
STATIC_DIR = (Path(__file__).resolve().parent.parent / "static").resolve()
DB_PATH = Path(os.environ.get("FANTASYCUBE_MESSAGE_DB", str(APP_DATA_DIR / "messages.sqlite3"))).expanduser()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _init_message_db() -> None:
    with sqlite3.connect(str(DB_PATH), timeout=10) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nickname TEXT NOT NULL DEFAULT '匿名用户',
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    try:
        DB_PATH.chmod(0o600)
    except OSError:
        pass


_init_message_db()


@system_bp.route("/health", methods=["GET"])
@system_bp.route("/api/v1/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "version": "1.0.0", "tools": 31, "background_jobs": True})


@system_bp.route("/api/messages", methods=["GET"])
def get_messages():
    try:
        with sqlite3.connect(str(DB_PATH), timeout=10) as connection:
            connection.execute("PRAGMA busy_timeout=10000")
            rows = connection.execute(
                "SELECT id, nickname, content, created_at FROM messages ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return jsonify([
            {"id": row[0], "nickname": row[1], "content": row[2], "created_at": row[3]}
            for row in rows
        ])
    except sqlite3.Error:
        return internal_error("unable to read messages")


@system_bp.route("/api/messages", methods=["POST"])
def post_message():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON object required"}), 400
    nickname = str(data.get("nickname") or "匿名用户").strip()[:20]
    content = str(data.get("content") or "").strip()
    if not content:
        return jsonify({"error": "留言内容不能为空"}), 400
    if len(content) > 1000:
        return jsonify({"error": "留言内容过长"}), 400
    try:
        with sqlite3.connect(str(DB_PATH), timeout=10) as connection:
            connection.execute("PRAGMA busy_timeout=10000")
            connection.execute(
                "INSERT INTO messages (nickname, content) VALUES (?, ?)",
                (nickname, content),
            )
        return jsonify({"ok": True, "nickname": nickname})
    except sqlite3.Error:
        return internal_error("unable to save message")


@system_bp.route("/api/messages/<int:msg_id>", methods=["DELETE"])
def delete_message(msg_id: int):
    admin_token = os.environ.get("FANTASYCUBE_ADMIN_TOKEN", "")
    if not admin_token:
        # A reverse proxy makes every public request appear to come from
        # localhost. Never use request.remote_addr as an authorization fallback.
        return jsonify({"error": "message deletion is disabled without an administrator token"}), 403
    if not hmac.compare_digest(supplied_bearer_token(), admin_token):
        return jsonify({"error": "administrator authentication required"}), 403
    try:
        with sqlite3.connect(str(DB_PATH), timeout=10) as connection:
            cursor = connection.execute("DELETE FROM messages WHERE id = ?", (msg_id,))
            if cursor.rowcount == 0:
                return jsonify({"error": "消息不存在"}), 404
        return jsonify({"ok": True})
    except sqlite3.Error:
        return internal_error("unable to delete message")


@system_bp.route("/", methods=["GET"])
def serve_root():
    return send_from_directory(STATIC_DIR, "index.html")


@system_bp.route("/privacy", methods=["GET"])
def privacy_policy():
    return send_from_directory(STATIC_DIR, "privacy.html")


@system_bp.route("/terms", methods=["GET"])
def terms_of_service():
    return send_from_directory(STATIC_DIR, "terms.html")


@system_bp.route("/robots.txt", methods=["GET"])
def robots_txt():
    return send_from_directory(STATIC_DIR, "robots.txt")


@system_bp.route("/sitemap.xml", methods=["GET"])
def sitemap_xml():
    return send_from_directory(STATIC_DIR, "sitemap.xml")


@system_bp.route("/<path:path>", methods=["GET"])
def serve_frontend(path: str):
    if path.startswith("api/"):
        abort(404)
    candidate = (STATIC_DIR / path).resolve()
    if candidate.is_relative_to(STATIC_DIR) and candidate.is_file():
        return send_from_directory(STATIC_DIR, path)
    return send_from_directory(STATIC_DIR, "index.html")


@system_bp.route("/api/docs", methods=["GET"])
def api_docs():
    """Interactive API documentation page"""
    endpoints = [
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/general/merge-pdfs", "desc": "合并多个PDF文件为一个", "params": "fileInput (xN)"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/general/split-pages", "desc": "按指定页数拆分PDF", "params": "fileInput, pageNumbers"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/general/rotate-pdf", "desc": "旋转PDF页面 (90/180/270度)", "params": "fileInput, angle"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/general/crop", "desc": "精确裁剪PDF页边距", "params": "fileInput, x, y, width, height"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/general/remove-pages", "desc": "按页码删除指定页面", "params": "fileInput, pageNumbers"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/general/preview-all-pages", "desc": "预览全部PDF页面缩略图", "params": "fileInput, dpi"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/general/preview-page", "desc": "预览单页PDF缩略图", "params": "fileInput, page, dpi"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/bookmarks/inspect", "desc": "读取 PDF 书签树", "params": "fileInput"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/bookmarks/export", "desc": "导出 PDF 书签 JSON", "params": "fileInput"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/bookmarks/suggest", "desc": "按字号与文本规则生成候选书签", "params": "fileInput, minSize, pageNumbers, ignorePattern"},
        {"cat": "页面编辑", "method": "POST", "path": "/api/v1/bookmarks/apply", "desc": "写入编辑后的书签树", "params": "fileInput, bookmarks"},
        {"cat": "水印标记", "method": "POST", "path": "/api/v1/security/add-watermark", "desc": "添加文字/图片水印", "params": "fileInput, watermarkText, fontSize, opacity, customColor"},
        {"cat": "水印标记", "method": "POST", "path": "/api/v1/misc/add-page-numbers", "desc": "自动添加页码", "params": "fileInput, startNumber, position"},
        {"cat": "安全保护", "method": "POST", "path": "/api/v1/security/add-password", "desc": "设置PDF打开密码", "params": "fileInput, password"},
        {"cat": "安全保护", "method": "POST", "path": "/api/v1/security/remove-password", "desc": "移除PDF密码保护", "params": "fileInput, password"},
        {"cat": "安全保护", "method": "POST", "path": "/api/v1/security/redact", "desc": "涂抹/隐藏敏感文字", "params": "fileInput, redactText"},
        {"cat": "安全保护", "method": "POST", "path": "/api/v1/security/get-info-on-pdf", "desc": "获取PDF文件属性信息", "params": "fileInput"},
        {"cat": "安全保护", "method": "POST", "path": "/api/v1/privacy/inspect", "desc": "扫描元数据、批注、链接、表单、附件和脚本风险", "params": "fileInput"},
        {"cat": "安全保护", "method": "POST", "path": "/api/v1/jobs/privacy-clean", "desc": "创建隔离的隐私清理任务", "params": "fileInput, metadata, annotations, links, forms, attachments, javascript, layers"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/convert/pdf/img", "desc": "PDF每页导出为图片", "params": "fileInput, imageFormat, dpi"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/convert/img/pdf", "desc": "多张图片合成为PDF", "params": "fileInput (xN), fitOption"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/convert/file/pdf", "desc": "基础 Office 内容提取转 PDF（兼容旧接口）", "params": "fileInput"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/jobs/office-convert", "desc": "LibreOffice 高保真 Office 转 PDF 任务", "params": "fileInput, timeout"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/jobs/pdfa", "desc": "Ghostscript PDF/A-1b/2b/3b 转换并可选 veraPDF 验证", "params": "fileInput, level, timeout"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/convert/pdf/word", "desc": "PDF转Word文档 (.docx)", "params": "fileInput"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/convert/pdf/xlsx", "desc": "PDF转Excel表格 (.xlsx)", "params": "fileInput"},
        {"cat": "格式转换", "method": "POST", "path": "/api/v1/convert/pdf/text", "desc": "PDF提取为纯文本 (.txt)", "params": "fileInput"},
        {"cat": "压缩修复", "method": "POST", "path": "/api/v1/misc/compress-pdf", "desc": "质量守门同步压缩；自动选择通过清晰度校验的最小结果", "params": "fileInput, profile, qualityFloor"},
        {"cat": "压缩修复", "method": "POST", "path": "/api/v1/jobs/compress", "desc": "创建隔离的智能压缩任务，支持候选对比与结构化报告", "params": "fileInput, profile, qualityFloor, timeout"},
        {"cat": "压缩修复", "method": "POST", "path": "/api/v1/jobs/repair", "desc": "创建隔离的 PDF 修复任务", "params": "fileInput, linearize"},
        {"cat": "提取分析", "method": "POST", "path": "/api/v1/jobs/ocr", "desc": "创建 OCR 可搜索 PDF 任务", "params": "fileInput, languages, deskew, rotatePages"},
        {"cat": "提取分析", "method": "POST", "path": "/api/v1/misc/extract-images", "desc": "提取PDF中所有嵌入图片", "params": "fileInput"},
        {"cat": "效率工具", "method": "POST", "path": "/api/v1/misc/remove-blanks", "desc": "删除PDF中所有空白页面", "params": "fileInput"},
        {"cat": "系统", "method": "GET", "path": "/health", "desc": "服务器健康检查", "params": "无"},
        {"cat": "系统", "method": "POST", "path": "/api/v1/jobs", "desc": "统一创建后台任务", "params": "operation, fileInput, 任务参数"},
        {"cat": "系统", "method": "GET", "path": "/api/v1/jobs", "desc": "任务列表与进度", "params": "limit"},
        {"cat": "系统", "method": "GET", "path": "/api/v1/jobs/capabilities", "desc": "查询服务器 OCR、压缩、修复、PDF/A 和 LibreOffice 引擎能力", "params": "无"},
        {"cat": "系统", "method": "GET", "path": "/api/v1/jobs/{id}", "desc": "查询单个任务", "params": "无"},
        {"cat": "系统", "method": "POST", "path": "/api/v1/jobs/{id}/cancel", "desc": "取消任务", "params": "无"},
        {"cat": "系统", "method": "POST", "path": "/api/v1/jobs/{id}/retry", "desc": "重试失败或取消的任务", "params": "无"},
        {"cat": "系统", "method": "GET", "path": "/api/v1/jobs/{id}/download", "desc": "下载任务结果", "params": "无"},
        {"cat": "系统", "method": "DELETE", "path": "/api/v1/jobs/{id}", "desc": "删除任务记录和文件", "params": "无"},
        {"cat": "系统", "method": "GET", "path": "/api/messages", "desc": "获取留言板消息列表", "params": "无"},
        {"cat": "系统", "method": "POST", "path": "/api/messages", "desc": "发布留言板消息", "params": "nickname, content"},
    ]
    
    # Group by category
    from collections import OrderedDict
    grouped = OrderedDict()
    for ep in endpoints:
        cat = ep["cat"]
        if cat not in grouped:
            grouped[cat] = []
        grouped[cat].append(ep)
    
    # Build table rows
    rows = []
    for cat, eps in grouped.items():
        rows.append(f'<tr class="cat-header"><td colspan="4">{cat}</td></tr>')
        for ep in eps:
            mc = {"GET": "#22c55e", "POST": "#3b82f6"}.get(ep["method"], "#6b7280")
            rows.append(f'<tr><td><span class="method" style="background:{mc}">{ep["method"]}</span></td><td><code>{ep["path"]}</code></td><td>{ep["desc"]}</td><td><code class="params">{ep["params"]}</code></td></tr>')
    rows_html = "".join(rows)
    base_url = html.escape(request.host_url.rstrip("/"), quote=True)

    page_html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FantasyCube API 文档</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Inter',sans-serif;background:#f8fafc;color:#1e293b}
.header{background:linear-gradient(135deg,#0066cc,#5b9eff);color:#fff;padding:40px 48px}
.header h1{font-size:28px;font-weight:700}
.header p{font-size:14px;opacity:.85;margin-top:8px}
.container{max-width:1100px;margin:0 auto;padding:32px 24px}
.endpoint-count{font-size:13px;color:#64748b;margin-bottom:24px}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.06)}
th,td{padding:12px 18px;text-align:left;font-size:13px}
th{background:#f1f5f9;font-weight:600;color:#475569;font-size:11px;text-transform:uppercase;letter-spacing:.5px}
td{border-bottom:1px solid #f1f5f9}
tr:hover td{background:#f8fafc}
.cat-header td{background:#eef2ff!important;font-weight:700;font-size:14px;color:#4338ca;padding:14px 18px;border-bottom:2px solid #c7d2fe}
.method{display:inline-block;padding:3px 10px;border-radius:6px;color:#fff;font-size:11px;font-weight:600;letter-spacing:.3px;min-width:48px;text-align:center}
code{font-family:'SF Mono','Fira Code','Cascadia Code',monospace;font-size:12px;background:#f1f5f9;padding:2px 8px;border-radius:4px}
code.params{background:#fef3c7;color:#92400e;font-size:11px}
.footer{text-align:center;color:#94a3b8;font-size:12px;padding:40px 0 20px}
@media(max-width:768px){.header{padding:28px 24px}.header h1{font-size:22px}.container{padding:16px}th,td{padding:8px 10px}}
</style>
</head>
<body>
<div class="header"><h1>FantasyCube API 文档</h1><p>28 tools - authenticated PDF processing API</p></div>
<div class="container">
<p class="endpoint-count">共 """ + str(len(endpoints)) + """ 个接口 - Base URL: <code>""" + base_url + """</code></p>
<table><thead><tr><th>Method</th><th>Endpoint</th><th>Description</th><th>Parameters</th></tr></thead><tbody>""" + rows_html + """</tbody></table>
	<div class="footer">FantasyCube v1.0.0 - authenticated processing with anonymous session isolation</div>
</div>
</body>
</html>"""
    return page_html




