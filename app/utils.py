# -*- coding: utf-8 -*-
#!/usr/bin/env python
"""FC PDF BOX - 42-in-1 PDF Toolbox Backend"""
import io, os, re, zipfile, tempfile, shutil, uuid, json, base64
from pathlib import Path
from datetime import datetime

from flask import Flask, request, send_file, jsonify
from flask_cors import CORS

from pypdf import PdfReader, PdfWriter
# from pypdf.generic import NameObject, ArrayObject, DictionaryObject, NumberObject, TextStringObject, FloatObject
# from pypdf.constants import PageLabelStyle
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw, ImageFont
import reportlab
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import pypdfium2 as pdfium
import pdfplumber
import pytesseract

app = Flask(__name__)
CORS(app)

# Tesseract config - auto-detect: bundled, system PATH, or common locations
import sys
_tess_paths = [
    '/usr/bin/tesseract',                                                    # Linux system
    '/usr/local/bin/tesseract',                                              # Linux local
    os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tesseract', 'tesseract.exe'),
    os.path.join(os.path.dirname(sys.executable), 'tesseract', 'tesseract.exe'),
    r'C:\Program Files\Tesseract-OCR\tesseract.exe',
    r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
]
_tess_found = None
for _tp in _tess_paths:
    if os.path.exists(_tp):
        _tess_found = _tp
        break
if _tess_found:
    pytesseract.pytesseract.tesseract_cmd = _tess_found
else:
    print('[FantasyCube] Tesseract not found. OCR disabled. Install: https://github.com/UB-Mannheim/tesseract/wiki')

TMP = Path(tempfile.gettempdir()) / "pdf-toolbox"
TMP.mkdir(parents=True, exist_ok=True)


def _default_data_dir() -> Path:
    """Return a writable per-user directory for persistent application data."""
    override = os.environ.get("FANTASYCUBE_DATA_DIR")
    if override:
        return Path(override).expanduser()

    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "FantasyCube"

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "FantasyCube"

    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "fantasycube"


APP_DATA_DIR = _default_data_dir()
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)

def cleanup(*paths):
    for p in paths:
        try: os.unlink(p)
        except OSError: pass

def make_tmp(suffix=".pdf"):
    p = TMP / f"{uuid.uuid4().hex}{suffix}"
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(p)

def send_pdf(writer_or_bytes, filename="output.pdf"):
    if isinstance(writer_or_bytes, PdfWriter):
        buf = io.BytesIO()
        writer_or_bytes.write(buf)
        buf.seek(0)
        data = buf
    elif isinstance(writer_or_bytes, bytes):
        data = io.BytesIO(writer_or_bytes)
    else:
        data = writer_or_bytes
    return send_file(data, mimetype="application/pdf",
                     as_attachment=True, download_name=filename)

def send_zip(files_dict, filename="output.zip"):
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, data in files_dict.items():
            zf.writestr(fname, data if isinstance(data, bytes) else data.read())
    zip_buf.seek(0)
    return send_file(zip_buf, mimetype="application/zip",
                     as_attachment=True, download_name=filename)

MAX_FILE_SIZE = int(os.environ.get("FANTASYCUBE_MAX_FILE_SIZE", 100 * 1024 * 1024))
MAX_TOTAL_UPLOAD_SIZE = int(os.environ.get("FANTASYCUBE_MAX_TOTAL_UPLOAD_SIZE", 200 * 1024 * 1024))
MAX_FILES = int(os.environ.get("FANTASYCUBE_MAX_FILES", 50))
MAX_RENDER_DPI = int(os.environ.get("FANTASYCUBE_MAX_RENDER_DPI", 300))
MAX_RENDER_PAGES = int(os.environ.get("FANTASYCUBE_MAX_RENDER_PAGES", 200))
MAX_RENDER_PIXELS = int(os.environ.get("FANTASYCUBE_MAX_RENDER_PIXELS", 40_000_000))
MAX_RENDER_TOTAL_PIXELS = int(os.environ.get("FANTASYCUBE_MAX_RENDER_TOTAL_PIXELS", 120_000_000))
Image.MAX_IMAGE_PIXELS = int(os.environ.get("FANTASYCUBE_MAX_IMAGE_PIXELS", 80_000_000))


def get_files(field="fileInput"):
    files = [f for f in request.files.getlist(field) if f and f.filename]
    if not files:
        return None, "no file uploaded", 400
    if len(files) > MAX_FILES:
        return None, f"too many files (max {MAX_FILES})", 413
    if request.content_length and request.content_length > MAX_TOTAL_UPLOAD_SIZE:
        return None, "total upload too large", 413

    total_size = 0
    for f in files:
        try:
            f.stream.seek(0, 2)
            size = f.stream.tell()
            f.stream.seek(0)
        except (OSError, AttributeError):
            return None, "unable to inspect uploaded file", 400
        if size > MAX_FILE_SIZE:
            return None, f"file too large ({size//1024//1024}MB, max {MAX_FILE_SIZE//1024//1024}MB)", 413
        total_size += size
        if total_size > MAX_TOTAL_UPLOAD_SIZE:
            return None, "total upload too large", 413
    return files, None, None

def page_range_spec(value, total_pages):
    """Parse page range like '1-3,5,7-9' into 0-based sorted indices.
    Returns only valid in-range pages. Rejects negative/invalid input."""
    if not value or not isinstance(value, str) or value.strip().lower() == "all":
        return list(range(total_pages))
    if total_pages <= 0:
        return []
    pages = set()
    for part in re.split(r"[,;\s]+", value.strip()):
        part = part.strip()
        if not part:
            continue
        try:
            if "-" in part:
                a_str, b_str = part.split("-", 1)
                a = max(0, int(a_str) - 1)
                b = min(int(b_str), total_pages)
                if a <= b:
                    pages.update(range(a, b))
            else:
                p = int(part) - 1
                if 0 <= p < total_pages:
                    pages.add(p)
        except (ValueError, TypeError):
            continue
    return sorted(pages)

def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def pdf_page_count(pdf_bytes):
    """Return page count without rendering the document."""
    pdf = pdfium.PdfDocument(pdf_bytes)
    try:
        return len(pdf)
    finally:
        try:
            pdf.close()
        except Exception:
            pass


def pdf_pages_to_images(pdf_bytes, dpi=150, max_pages=None, page_indices=None, max_total_pixels=None):
    """Convert selected PDF pages to PIL images with resource limits."""
    dpi = max(36, min(int(dpi), MAX_RENDER_DPI))
    pdf = pdfium.PdfDocument(pdf_bytes)
    images = []
    try:
        total = len(pdf)
        if page_indices is None:
            count = total if max_pages is None else min(total, max_pages)
            indices = range(count)
        else:
            indices = [i for i in page_indices if 0 <= i < total]
            if max_pages is not None:
                indices = indices[:max_pages]

        if len(indices) > MAX_RENDER_PAGES:
            raise ValueError(f"too many pages to render (max {MAX_RENDER_PAGES})")

        scale = dpi / 72.0
        pixel_budget = MAX_RENDER_TOTAL_PIXELS if max_total_pixels is None else max_total_pixels
        rendered_pixels = 0
        for i in indices:
            page = pdf[i]
            try:
                width, height = page.get_size()
                pixel_count = int(width * scale) * int(height * scale)
                if pixel_count > MAX_RENDER_PIXELS:
                    raise ValueError("page is too large to render safely")
                rendered_pixels += pixel_count
                if rendered_pixels > pixel_budget:
                    raise ValueError("PDF is too large to render safely at this DPI")
                bitmap = page.render(scale=scale)
                try:
                    images.append(bitmap.to_pil().copy())
                finally:
                    try:
                        bitmap.close()
                    except Exception:
                        pass
            finally:
                try:
                    page.close()
                except Exception:
                    pass
        return images
    finally:
        try:
            pdf.close()
        except Exception:
            pass



# ================================================================
#  Error Handling & Security
# ================================================================


def require_files(field="fileInput"):
    """Decorator: ensure file(s) are present and within size limits."""
    from functools import wraps
    from flask import jsonify
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            files = request.files.getlist(field)
            if not files or not any(f.filename for f in files):
                return jsonify({"error": "no file uploaded"}), 400
            for f in files:
                f.stream.seek(0, 2)  # seek to end
                size = f.stream.tell()
                f.stream.seek(0)     # reset
                if size > MAX_FILE_SIZE:
                    return jsonify({"error": f"file too large: {f.filename} ({size} bytes, max {MAX_FILE_SIZE})"}), 413
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# ================================================================
#  Rate Limiter (in-memory, IP-based)
# ================================================================
import time, threading
from collections import defaultdict

_rate_limit_store = defaultdict(list)
_rate_limit_lock = threading.Lock()
RATE_LIMIT_WINDOW = 60       # seconds
RATE_LIMIT_MAX = 60          # max requests per window per IP
RATE_LIMIT_UPLOAD_MAX = 10   # max upload requests per window per IP

def rate_limit_middleware():
    """WSGI middleware: apply rate limiting before Flask routes."""
    from flask import request, jsonify
    def _limiter():
        ip = request.remote_addr or "127.0.0.1"
        now = time.time()
        path = request.path
        is_upload = request.method == "POST" and any(
            p in path.lower() for p in ["upload", "merge", "split", "convert", "compress", "watermark",
                                         "rotate", "crop", "remove", "extract", "redact", "password",
                                         "decrypt", "encrypt", "page-numbers", "remove-blanks", "jobs", "ocr", "repair"]
        )
        max_req = RATE_LIMIT_UPLOAD_MAX if is_upload else RATE_LIMIT_MAX
        bucket = (ip, "upload" if is_upload else "general")
        with _rate_limit_lock:
            times = _rate_limit_store[bucket]
            times = [t for t in times if now - t < RATE_LIMIT_WINDOW]
            _rate_limit_store[bucket] = times
            if len(times) >= max_req:
                return jsonify({
                    "error": "请求过于频繁，请稍后再试",
                    "retry_after": RATE_LIMIT_WINDOW - int(now - min(times)) if times else RATE_LIMIT_WINDOW
                }), 429
            times.append(now)
        return None
    return _limiter

# Cleanup thread for rate limit store
def _cleanup_rate_limits():
    while True:
        time.sleep(300)  # every 5 minutes
        now = time.time()
        with _rate_limit_lock:
            for bucket in list(_rate_limit_store.keys()):
                _rate_limit_store[bucket] = [t for t in _rate_limit_store[bucket] if now - t < RATE_LIMIT_WINDOW]
                if not _rate_limit_store[bucket]:
                    del _rate_limit_store[bucket]

_cleanup_thread = threading.Thread(target=_cleanup_rate_limits, daemon=True)
_cleanup_thread.start()

# ================================================================
#  Security Headers Middleware
# ================================================================
def security_headers_middleware(app):
    """Add security-related HTTP headers to every response."""
    from flask import g
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Server"] = "FantasyCube"
        # CSP: allow self + inline styles (needed for React inline styles)
        csp = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "connect-src 'self' blob:; "
            "frame-ancestors 'none'; "
            "form-action 'self'"
        )
        response.headers["Content-Security-Policy"] = csp
        return response

def register_error_handlers(app):
    """Register global error handlers on the Flask app."""
    from flask import jsonify

    @app.errorhandler(413)
    def too_large(e):
        return jsonify({"error": "file too large"}), 413

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "internal server error"}), 500
