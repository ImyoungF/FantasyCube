# -*- coding: utf-8 -*-
"""FantasyCube PDF Toolbox backend."""
from __future__ import annotations

import ipaddress
import logging
import os
import secrets

from flask import Flask, request
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from blueprints.convert import convert_bp
from blueprints.assistant import assistant_bp
from blueprints.admin import admin_bp
from blueprints.bookmarks import bookmarks_bp
from blueprints.general import general_bp
from blueprints.jobs import jobs_bp
from blueprints.misc import misc_bp
from blueprints.security import security_bp
from blueprints.system import system_bp
from utils import (
    APP_DATA_DIR,
    MAX_FILES,
    MAX_TOTAL_UPLOAD_SIZE,
    access_control_middleware,
    owner_session_middleware,
    rate_limit_middleware,
    register_error_handlers,
    request_id_middleware,
    security_headers_middleware,
)

logging.basicConfig(
    level=os.environ.get("FANTASYCUBE_LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
LOGGER = logging.getLogger("fantasycube.server")


def _truthy(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _is_loopback_host(host: str) -> bool:
    value = (host or "").strip().lower()
    if value in {"localhost", "127.0.0.1", "::1"}:
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


MODE = os.environ.get("FANTASYCUBE_MODE", "server").strip().lower()
BIND_HOST = "127.0.0.1" if MODE == "desktop" else os.environ.get("FANTASYCUBE_HOST", "127.0.0.1").strip()
REQUIRE_AUTH = _truthy("FANTASYCUBE_REQUIRE_AUTH")
API_TOKEN = os.environ.get("FANTASYCUBE_API_TOKEN", "")
ADMIN_TOKEN = os.environ.get("FANTASYCUBE_ADMIN_TOKEN", "")
if API_TOKEN and len(API_TOKEN) < 24:
    raise RuntimeError("FANTASYCUBE_API_TOKEN must contain at least 24 characters")
if ADMIN_TOKEN and len(ADMIN_TOKEN) < 24:
    raise RuntimeError("FANTASYCUBE_ADMIN_TOKEN must contain at least 24 characters")
if API_TOKEN and ADMIN_TOKEN and secrets.compare_digest(API_TOKEN, ADMIN_TOKEN):
    raise RuntimeError("FANTASYCUBE_ADMIN_TOKEN must be different from FANTASYCUBE_API_TOKEN")
if REQUIRE_AUTH and len(API_TOKEN) < 24:
    raise RuntimeError("FANTASYCUBE_REQUIRE_AUTH requires FANTASYCUBE_API_TOKEN with at least 24 characters")
AUTH_ENABLED = REQUIRE_AUTH or bool(API_TOKEN)
if not _is_loopback_host(BIND_HOST) and len(API_TOKEN) < 24:
    raise RuntimeError("Non-loopback binding requires FANTASYCUBE_API_TOKEN with at least 24 characters")

PUBLIC_MODE = _truthy("FANTASYCUBE_PUBLIC_MODE")
SESSION_SECRET = os.environ.get("FANTASYCUBE_SESSION_SECRET", "").strip()
if SESSION_SECRET and len(SESSION_SECRET) < 32:
    raise RuntimeError("FANTASYCUBE_SESSION_SECRET must contain at least 32 characters")
if PUBLIC_MODE and len(SESSION_SECRET) < 32:
    raise RuntimeError("FANTASYCUBE_PUBLIC_MODE requires FANTASYCUBE_SESSION_SECRET with at least 32 characters")
if not SESSION_SECRET:
    secret_path = APP_DATA_DIR / "session.secret"
    try:
        SESSION_SECRET = secret_path.read_text(encoding="utf-8").strip()
    except OSError:
        SESSION_SECRET = ""
    if len(SESSION_SECRET) < 32:
        SESSION_SECRET = secrets.token_urlsafe(48)
        secret_path.write_text(SESSION_SECRET, encoding="utf-8")
        try:
            secret_path.chmod(0o600)
        except OSError:
            pass


app = Flask(__name__)
app.secret_key = SESSION_SECRET
app.config.update(
    MAX_CONTENT_LENGTH=MAX_TOTAL_UPLOAD_SIZE,
    MAX_FORM_MEMORY_SIZE=min(MAX_TOTAL_UPLOAD_SIZE, 16 * 1024 * 1024),
    MAX_FORM_PARTS=max(100, MAX_FILES * 4),
    JSON_SORT_KEYS=False,
    SESSION_COOKIE_NAME="fantasycube_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=_truthy("FANTASYCUBE_SESSION_COOKIE_SECURE", "1" if PUBLIC_MODE else "0"),
    PERMANENT_SESSION_LIFETIME=7 * 24 * 60 * 60,
    SESSION_REFRESH_EACH_REQUEST=False,
)

if _truthy("FANTASYCUBE_TRUST_PROXY"):
    # Enable only behind exactly one trusted reverse proxy.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

cors_setting = os.environ.get(
    "FANTASYCUBE_ORIGINS",
    "http://127.0.0.1:5173,http://localhost:5173",
)
if cors_setting.strip() == "*":
    LOGGER.warning("Ignoring wildcard CORS; configure explicit trusted origins instead")
    origins = ["http://127.0.0.1:5173", "http://localhost:5173"]
else:
    origins = [value.strip() for value in cors_setting.split(",") if value.strip()]
CORS(
    app,
    origins=origins,
    methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-FantasyCube-Token"],
    expose_headers=[
        "Content-Disposition",
        "X-Compression-Savings",
        "X-Visual-Quality",
        "X-Compression-Engine",
        "X-Removed-Blank-Pages",
        "X-Request-Id",
    ],
    max_age=600,
)

request_id_middleware(app)
owner_session_middleware(app)
access_control_middleware(app)
security_headers_middleware(app)
_rate_limiter = rate_limit_middleware()


@app.before_request
def check_rate_limit():
    if app.config.get("TESTING") or _truthy("FANTASYCUBE_DISABLE_RATE_LIMIT"):
        return None
    if request.path in {"/api/v1/health", "/health"}:
        return None
    return _rate_limiter()


for blueprint in (general_bp, security_bp, convert_bp, misc_bp, bookmarks_bp, system_bp, jobs_bp, assistant_bp, admin_bp):
    app.register_blueprint(blueprint)

register_error_handlers(app)


if __name__ == "__main__":
    try:
        port = int(os.environ.get("PORT", "8082"))
    except ValueError as exc:
        raise SystemExit("PORT must be an integer") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("PORT must be between 1 and 65535")

    if MODE == "desktop":
        import threading
        import webview

        def start_flask() -> None:
            app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)

        threading.Thread(target=start_flask, daemon=True, name="fantasycube-desktop-server").start()
        webview.create_window(
            "FantasyCube - PDF Toolbox",
            f"http://127.0.0.1:{port}",
            width=1400,
            height=900,
            min_size=(900, 600),
            text_select=True,
        )
        webview.start()
    else:
        LOGGER.info("Starting server on %s:%s (authentication=%s)", BIND_HOST, port, AUTH_ENABLED)
        from waitress import serve

        serve(app, host=BIND_HOST, port=port, ident="FantasyCube")
