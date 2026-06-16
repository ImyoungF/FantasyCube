# -*- coding: utf-8 -*-
# !/usr/bin/env python
"""FantasyCube PDF Toolbox Backend - v1.0.0"""
import os, sys

from flask import Flask, request, jsonify
from flask_cors import CORS

from utils import (
    TMP, _tess_found, pytesseract, register_error_handlers,
    rate_limit_middleware, security_headers_middleware, MAX_TOTAL_UPLOAD_SIZE,
)
from blueprints.general import general_bp
from blueprints.security import security_bp
from blueprints.convert import convert_bp
from blueprints.misc import misc_bp
from blueprints.system import system_bp
from blueprints.jobs import jobs_bp

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_TOTAL_UPLOAD_SIZE

# ---- CORS Configuration ----
# Restrict origins in production via FANTASYCUBE_ORIGINS env var
# Comma-separated list: "https://yourdomain.com,http://localhost:5173"
cors_origins = os.environ.get("FANTASYCUBE_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
if cors_origins == "*":
    CORS(app)
else:
    origins_list = [o.strip() for o in cors_origins.split(",") if o.strip()]
    CORS(app, origins=origins_list)

# ---- Security Middleware ----
security_headers_middleware(app)
_rate_limiter = rate_limit_middleware()

@app.before_request
def check_rate_limit():
    """Apply rate limiting before every request (skip health checks and tests)."""
    if app.config.get("TESTING") or os.environ.get("FANTASYCUBE_DISABLE_RATE_LIMIT") == "1":
        return None
    if request.path == "/api/v1/health" or request.path == "/health":
        return None
    result = _rate_limiter()
    if result is not None:
        return result

# Register blueprints
app.register_blueprint(general_bp)
app.register_blueprint(security_bp)
app.register_blueprint(convert_bp)
app.register_blueprint(misc_bp)
app.register_blueprint(system_bp)
app.register_blueprint(jobs_bp)

# Ensure tmp directory
TMP.mkdir(parents=True, exist_ok=True)
register_error_handlers(app)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8082))
    mode = os.environ.get("FANTASYCUBE_MODE", "server")

    if mode == "desktop":
        import threading, webview
        def start_flask():
            app.run(host="127.0.0.1", port=port, debug=False)
        t = threading.Thread(target=start_flask, daemon=True)
        t.start()
        webview.create_window(
            "FantasyCube - PDF Toolbox",
            f"http://localhost:{port}",
            width=1400, height=900,
            min_size=(900, 600),
            text_select=True,
        )
        webview.start()
    else:
        host = os.environ.get("FANTASYCUBE_HOST", "127.0.0.1")
        print(f"[FantasyCube] Starting server on {host}:{port}")
        from waitress import serve
        serve(app, host=host, port=port)
