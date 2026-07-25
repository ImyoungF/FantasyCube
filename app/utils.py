# -*- coding: utf-8 -*-
"""Shared validation, response, and HTTP-security helpers for FantasyCube."""
from __future__ import annotations

import hmac
import io
import logging
import os
import re
import secrets
import tempfile
import threading
import time
import uuid
import warnings
import zipfile
from collections import defaultdict
from functools import wraps
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import pypdfium2 as pdfium
import pytesseract
from flask import g, jsonify, request, send_file, session
from PIL import Image
from pypdf import PdfReader, PdfWriter
from werkzeug.exceptions import BadRequest, HTTPException, RequestEntityTooLarge

LOGGER = logging.getLogger("fantasycube")

REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
OWNER_ID_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def current_request_id() -> str:
    return str(getattr(g, "request_id", "") or uuid.uuid4().hex)



def current_owner_id() -> str:
    """Return the anonymous browser-session owner identifier for this request."""
    owner_id = str(getattr(g, "owner_id", "") or "")
    if not OWNER_ID_PATTERN.fullmatch(owner_id):
        raise RuntimeError("request owner session is unavailable")
    return owner_id


def owner_session_middleware(app) -> None:
    """Assign a signed, HttpOnly anonymous owner session to API clients."""
    @app.before_request
    def assign_owner_session():
        if not request.path.startswith("/api/") or request.path in {"/api/v1/health"}:
            return None
        owner_id = str(session.get("owner_id") or "")
        if not OWNER_ID_PATTERN.fullmatch(owner_id):
            owner_id = secrets.token_hex(32)
            session.clear()
            session["owner_id"] = owner_id
            session.permanent = True
        g.owner_id = owner_id
        return None


def supplied_bearer_token() -> str:
    """Extract the supported API credential without logging or normalizing it."""
    supplied = request.headers.get("Authorization", "").strip()
    if supplied.lower().startswith("bearer "):
        return supplied[7:].strip()
    return request.headers.get("X-FantasyCube-Token", "").strip()


def internal_error(public_message: str = "internal server error", status: int = 500):
    """Log the active exception and return a sanitized response with a request ID."""
    request_id = current_request_id()
    LOGGER.exception(
        "Request failed [%s] %s %s",
        request_id,
        request.method,
        request.path,
    )
    return jsonify({"error": public_message, "request_id": request_id}), status


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    try:
        value = int(os.environ.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, value)


# Tesseract config: bundled, system PATH, or common locations.
_tess_paths = [
    "/usr/bin/tesseract",
    "/usr/local/bin/tesseract",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "tesseract", "tesseract.exe"),
    os.path.join(os.path.dirname(os.sys.executable), "tesseract", "tesseract.exe"),
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]
_tess_found = next((path for path in _tess_paths if os.path.isfile(path)), None)
if _tess_found:
    pytesseract.pytesseract.tesseract_cmd = _tess_found

TMP = Path(tempfile.gettempdir()) / "fantasycube-pdf-toolbox"
TMP.mkdir(parents=True, exist_ok=True)


def _default_data_dir() -> Path:
    override = os.environ.get("FANTASYCUBE_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "FantasyCube"
    if os.sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "FantasyCube"
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "fantasycube"


APP_DATA_DIR = _default_data_dir()
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
try:
    APP_DATA_DIR.chmod(0o700)
except OSError:
    pass

MAX_FILE_SIZE = _env_int("FANTASYCUBE_MAX_FILE_SIZE", 100 * 1024 * 1024)
MAX_TOTAL_UPLOAD_SIZE = _env_int("FANTASYCUBE_MAX_TOTAL_UPLOAD_SIZE", 200 * 1024 * 1024)
MAX_FILES = _env_int("FANTASYCUBE_MAX_FILES", 50)
MAX_PDF_PAGES = _env_int("FANTASYCUBE_MAX_PDF_PAGES", 2_000)
MAX_RENDER_DPI = _env_int("FANTASYCUBE_MAX_RENDER_DPI", 300, 36)
MAX_RENDER_PAGES = _env_int("FANTASYCUBE_MAX_RENDER_PAGES", 200)
MAX_RENDER_PIXELS = _env_int("FANTASYCUBE_MAX_RENDER_PIXELS", 40_000_000)
MAX_RENDER_TOTAL_PIXELS = _env_int("FANTASYCUBE_MAX_RENDER_TOTAL_PIXELS", 120_000_000)
MAX_IMAGE_PIXELS = _env_int("FANTASYCUBE_MAX_IMAGE_PIXELS", 80_000_000)
MAX_OFFICE_MEMBERS = _env_int("FANTASYCUBE_MAX_OFFICE_MEMBERS", 10_000)
MAX_OFFICE_UNCOMPRESSED = _env_int("FANTASYCUBE_MAX_OFFICE_UNCOMPRESSED", 512 * 1024 * 1024)
MAX_ARCHIVE_OUTPUT = _env_int("FANTASYCUBE_MAX_ARCHIVE_OUTPUT", 512 * 1024 * 1024)
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

PDF_EXTENSIONS = {".pdf"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
OOXML_EXTENSIONS = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}
OFFICE_EXTENSIONS = OOXML_EXTENSIONS | {".doc", ".xls", ".ppt", ".rtf"}


def cleanup(*paths: str | os.PathLike[str]) -> None:
    for path in paths:
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            LOGGER.debug("Unable to remove temporary path", exc_info=True)


def make_tmp(suffix: str = ".pdf") -> str:
    suffix = suffix if re.fullmatch(r"\.[A-Za-z0-9]{1,12}", suffix or "") else ".tmp"
    path = TMP / f"{uuid.uuid4().hex}{suffix.lower()}"
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


def send_pdf(writer_or_bytes, filename: str = "output.pdf"):
    if isinstance(writer_or_bytes, PdfWriter):
        data = io.BytesIO()
        writer_or_bytes.write(data)
        data.seek(0)
    elif isinstance(writer_or_bytes, bytes):
        data = io.BytesIO(writer_or_bytes)
    else:
        data = writer_or_bytes
    return send_file(data, mimetype="application/pdf", as_attachment=True, download_name=filename)


def safe_archive_name(value: object, fallback: str = "file.bin") -> str:
    """Return a flat, portable ZIP member name without traversal components."""
    raw = str(value or "").replace("\\", "/")
    name = PurePosixPath(raw).name
    name = re.sub(r"[\x00-\x1f\x7f]+", "_", name)
    name = re.sub(r"[^\w.\-()\u4e00-\u9fff]+", "_", name, flags=re.UNICODE).strip(" .")
    if not name or name in {".", ".."}:
        name = fallback
    return name[:180]


def send_zip(files, filename: str = "output.zip", *, empty_error: str = "archive has no entries"):
    """Build a bounded ZIP from a mapping or iterable of ``(name, data)`` pairs.

    The archive itself spills to disk after 16 MiB, and iterable inputs let
    callers generate one entry at a time instead of retaining every output in
    memory.
    """
    spool = tempfile.SpooledTemporaryFile(max_size=16 * 1024 * 1024, mode="w+b")
    total = 0
    used: set[str] = set()
    try:
        items = files.items() if hasattr(files, "items") else iter(files)
        entry_count = 0
        with zipfile.ZipFile(spool, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
            for index, (raw_name, raw_data) in enumerate(items, start=1):
                entry_count += 1
                name = safe_archive_name(raw_name, f"file-{index}.bin")
                stem, suffix = os.path.splitext(name)
                candidate = name
                counter = 2
                while candidate.casefold() in used:
                    candidate = f"{stem}_{counter}{suffix}"
                    counter += 1
                used.add(candidate.casefold())
                with archive.open(candidate, "w") as destination:
                    if isinstance(raw_data, bytes):
                        chunks = (raw_data[offset:offset + 1024 * 1024] for offset in range(0, len(raw_data), 1024 * 1024))
                    elif hasattr(raw_data, "read"):
                        chunks = iter(lambda: raw_data.read(1024 * 1024), b"")
                    else:
                        raise TypeError("archive entries must be bytes or binary streams")
                    for chunk in chunks:
                        if not isinstance(chunk, bytes):
                            raise TypeError("archive entries must be bytes or binary streams")
                        total += len(chunk)
                        if total > MAX_ARCHIVE_OUTPUT:
                            raise ValueError("generated archive is too large")
                        destination.write(chunk)
        if entry_count == 0:
            raise ValueError(empty_error)
        spool.seek(0)
        response = send_file(
            spool,
            mimetype="application/zip",
            as_attachment=True,
            download_name=safe_archive_name(filename, "output.zip"),
        )
        response.call_on_close(spool.close)
        return response
    except Exception:
        spool.close()
        raise


def _stream_size(file_storage) -> int:
    position = file_storage.stream.tell()
    try:
        file_storage.stream.seek(0, os.SEEK_END)
        return int(file_storage.stream.tell())
    finally:
        file_storage.stream.seek(position)


def _validate_pdf_upload(file_storage, *, allow_encrypted: bool = False) -> str | None:
    original_position = file_storage.stream.tell()
    try:
        file_storage.stream.seek(0)
        header = file_storage.stream.read(1024)
        normalized = header.lstrip(b"\x00\t\r\n \xef\xbb\xbf")
        if not normalized.startswith(b"%PDF-"):
            return "uploaded content is not a PDF"
        file_storage.stream.seek(0)
        reader = PdfReader(file_storage.stream, strict=False)
        if reader.is_encrypted:
            if not allow_encrypted:
                return "encrypted PDF is not supported by this operation"
            return None
        pages = len(reader.pages)
        if pages < 1:
            return "PDF has no pages"
        if pages > MAX_PDF_PAGES:
            return f"PDF has too many pages (max {MAX_PDF_PAGES})"
        return None
    except Exception:
        return "unable to parse uploaded PDF"
    finally:
        file_storage.stream.seek(original_position)


def _validate_image_upload(file_storage) -> str | None:
    suffix = Path(file_storage.filename or "").suffix.lower()
    if suffix not in IMAGE_EXTENSIONS:
        return "unsupported image format"
    original_position = file_storage.stream.tell()
    try:
        file_storage.stream.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(file_storage.stream) as image:
                if image.format not in {"PNG", "JPEG", "WEBP", "TIFF", "BMP", "GIF"}:
                    return "unsupported image format"
                width, height = image.size
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    return "image dimensions are too large"
                image.verify()
        return None
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        return "image dimensions are too large"
    except Exception:
        return "unable to parse uploaded image"
    finally:
        file_storage.stream.seek(original_position)


def _zip_member_is_safe(name: str) -> bool:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    return not path.is_absolute() and ".." not in path.parts and not re.match(r"^[A-Za-z]:", normalized)


def _validate_office_zip(file_storage) -> str | None:
    original_position = file_storage.stream.tell()
    try:
        file_storage.stream.seek(0)
        with zipfile.ZipFile(file_storage.stream) as archive:
            members = archive.infolist()
            if len(members) > MAX_OFFICE_MEMBERS:
                return "Office document contains too many archive members"
            names = {member.filename.replace("\\", "/") for member in members}
            suffix = Path(file_storage.filename or "").suffix.lower()
            required = {
                ".docx": {"[Content_Types].xml", "word/document.xml"},
                ".xlsx": {"[Content_Types].xml", "xl/workbook.xml"},
                ".pptx": {"[Content_Types].xml", "ppt/presentation.xml"},
                ".odt": {"mimetype", "content.xml"},
                ".ods": {"mimetype", "content.xml"},
                ".odp": {"mimetype", "content.xml"},
            }.get(suffix, set())
            if required and not required.issubset(names):
                return "Office document structure does not match its extension"
            total = 0
            for member in members:
                if member.flag_bits & 0x1:
                    return "encrypted Office documents are not supported"
                if not _zip_member_is_safe(member.filename):
                    return "Office document contains an unsafe archive path"
                total += max(0, member.file_size)
                if total > MAX_OFFICE_UNCOMPRESSED:
                    return "Office document expands beyond the safe limit"
                if member.compress_size > 0 and member.file_size > 1024 * 1024 and member.file_size / member.compress_size > 200:
                    return "Office document contains a suspicious compression ratio"
        return None
    except (zipfile.BadZipFile, OSError):
        return "unable to parse Office document"
    finally:
        file_storage.stream.seek(original_position)


def _validate_office_upload(file_storage, *, legacy_text_only: bool = False) -> str | None:
    suffix = Path(file_storage.filename or "").suffix.lower()
    allowed = {".docx", ".xlsx", ".pptx"} if legacy_text_only else OFFICE_EXTENSIONS
    if suffix not in allowed:
        return f"unsupported Office format: {suffix or 'no extension'}"
    if suffix in OOXML_EXTENSIONS:
        return _validate_office_zip(file_storage)

    original_position = file_storage.stream.tell()
    try:
        file_storage.stream.seek(0)
        header = file_storage.stream.read(16)
        if suffix == ".rtf":
            return None if header.lstrip().startswith(b"{\\rtf") else "invalid RTF document"
        ole_magic = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        return None if header.startswith(ole_magic) else "invalid legacy Office document"
    finally:
        file_storage.stream.seek(original_position)


def get_files(
    field: str = "fileInput",
    *,
    kind: str = "pdf",
    allow_encrypted: bool = False,
    max_files: int | None = None,
):
    files = [item for item in request.files.getlist(field) if item and item.filename]
    if not files:
        return None, "no file uploaded", 400
    allowed_count = min(MAX_FILES, max_files) if max_files is not None else MAX_FILES
    if len(files) > allowed_count:
        return None, f"too many files (max {allowed_count})", 413
    if request.content_length and request.content_length > MAX_TOTAL_UPLOAD_SIZE:
        return None, "total upload too large", 413

    total_size = 0
    for item in files:
        try:
            size = _stream_size(item)
        except (OSError, AttributeError):
            return None, "unable to inspect uploaded file", 400
        if size <= 0:
            return None, "empty files are not allowed", 400
        if size > MAX_FILE_SIZE:
            return None, f"file too large ({size // 1024 // 1024}MB, max {MAX_FILE_SIZE // 1024 // 1024}MB)", 413
        total_size += size
        if total_size > MAX_TOTAL_UPLOAD_SIZE:
            return None, "total upload too large", 413

        if kind == "pdf":
            error = _validate_pdf_upload(item, allow_encrypted=allow_encrypted)
        elif kind == "image":
            error = _validate_image_upload(item)
        elif kind == "office":
            error = _validate_office_upload(item)
        elif kind == "office_legacy":
            error = _validate_office_upload(item, legacy_text_only=True)
        elif kind == "any":
            error = None
        else:
            raise ValueError(f"unknown upload kind: {kind}")
        if error:
            return None, error, 400
        item.stream.seek(0)
    return files, None, None


def require_files(field: str = "fileInput", *, kind: str = "pdf"):
    def decorator(function):
        @wraps(function)
        def wrapper(*args, **kwargs):
            files, error, status = get_files(field, kind=kind)
            if error:
                return jsonify({"error": error}), status
            return function(*args, **kwargs)

        return wrapper

    return decorator


def page_range_spec(value, total_pages: int) -> list[int]:
    """Parse ``1-3,5`` into sorted zero-based page indexes."""
    if not value or not isinstance(value, str) or value.strip().lower() == "all":
        return list(range(max(0, total_pages)))
    if total_pages <= 0:
        return []
    pages: set[int] = set()
    for part in re.split(r"[,;\s]+", value.strip()):
        if not part:
            continue
        if re.fullmatch(r"\d+", part):
            page = int(part) - 1
            if 0 <= page < total_pages:
                pages.add(page)
            continue
        match = re.fullmatch(r"(\d+)-(\d+)", part)
        if not match:
            continue
        start, end = int(match.group(1)), int(match.group(2))
        if start > end:
            start, end = end, start
        pages.update(range(max(1, start) - 1, min(total_pages, end)))
    return sorted(pages)


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(value or ""))
    if not match:
        raise ValueError("invalid color")
    token = match.group(1)
    return tuple(int(token[index:index + 2], 16) for index in (0, 2, 4))


def pdf_page_count(pdf_bytes: bytes) -> int:
    pdf = pdfium.PdfDocument(pdf_bytes)
    try:
        return len(pdf)
    finally:
        pdf.close()


def iter_pdf_page_images(
    pdf_bytes: bytes,
    dpi: int = 150,
    max_pages: int | None = None,
    page_indices=None,
    max_total_pixels: int | None = None,
):
    """Yield ``(zero_based_index, PIL image)`` while bounding render work."""
    dpi = max(36, min(int(dpi), MAX_RENDER_DPI))
    pdf = pdfium.PdfDocument(pdf_bytes)
    try:
        total = len(pdf)
        if page_indices is None:
            count = total if max_pages is None else min(total, max_pages)
            indices = list(range(count))
        else:
            indices = [index for index in page_indices if 0 <= index < total]
            if max_pages is not None:
                indices = indices[:max_pages]
        if len(indices) > MAX_RENDER_PAGES:
            raise ValueError(f"too many pages to render (max {MAX_RENDER_PAGES})")

        scale = dpi / 72.0
        pixel_budget = MAX_RENDER_TOTAL_PIXELS if max_total_pixels is None else max_total_pixels
        rendered_pixels = 0
        for index in indices:
            page = pdf[index]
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
                    image = bitmap.to_pil().copy()
                finally:
                    bitmap.close()
            finally:
                page.close()
            yield index, image
    finally:
        pdf.close()


def pdf_pages_to_images(
    pdf_bytes: bytes,
    dpi: int = 150,
    max_pages: int | None = None,
    page_indices=None,
    max_total_pixels: int | None = None,
):
    return [
        image
        for _index, image in iter_pdf_page_images(
            pdf_bytes,
            dpi=dpi,
            max_pages=max_pages,
            page_indices=page_indices,
            max_total_pixels=max_total_pixels,
        )
    ]


_rate_limit_store: defaultdict[tuple[str, str], list[float]] = defaultdict(list)
_rate_limit_lock = threading.Lock()
RATE_LIMIT_WINDOW = _env_int("FANTASYCUBE_RATE_LIMIT_WINDOW", 60)
RATE_LIMIT_MAX = _env_int("FANTASYCUBE_RATE_LIMIT_MAX", 60)
RATE_LIMIT_UPLOAD_MAX = _env_int("FANTASYCUBE_RATE_LIMIT_UPLOAD_MAX", 10)


def rate_limit_middleware():
    def limiter():
        client = request.remote_addr or "unknown"
        now = time.monotonic()
        path = request.path.lower()
        content_type = (request.content_type or "").lower()
        upload = request.method in {"POST", "PUT", "PATCH"} and (
            content_type.startswith("multipart/form-data")
            or any(
                token in path
                for token in (
                    "merge", "split", "convert", "compress", "watermark",
                    "jobs", "ocr", "repair", "preview", "crop", "redact",
                )
            )
        )
        maximum = RATE_LIMIT_UPLOAD_MAX if upload else RATE_LIMIT_MAX
        bucket = (client, "upload" if upload else "general")
        with _rate_limit_lock:
            recent = [stamp for stamp in _rate_limit_store[bucket] if now - stamp < RATE_LIMIT_WINDOW]
            if len(recent) >= maximum:
                retry_after = max(1, RATE_LIMIT_WINDOW - int(now - min(recent)))
                response = jsonify({"error": "too many requests", "retry_after": retry_after})
                response.status_code = 429
                response.headers["Retry-After"] = str(retry_after)
                _rate_limit_store[bucket] = recent
                return response
            recent.append(now)
            _rate_limit_store[bucket] = recent
        return None

    return limiter


def _cleanup_rate_limits() -> None:
    while True:
        time.sleep(300)
        now = time.monotonic()
        with _rate_limit_lock:
            for bucket in list(_rate_limit_store):
                recent = [stamp for stamp in _rate_limit_store[bucket] if now - stamp < RATE_LIMIT_WINDOW]
                if recent:
                    _rate_limit_store[bucket] = recent
                else:
                    del _rate_limit_store[bucket]


threading.Thread(target=_cleanup_rate_limits, daemon=True, name="fantasycube-rate-limit-cleanup").start()


def _origin_allowed(origin: str) -> bool:
    try:
        origin_parts = urlsplit(origin)
        request_parts = urlsplit(request.host_url)
    except ValueError:
        return False
    if not origin_parts.scheme or not origin_parts.netloc:
        return False
    if (
        origin_parts.scheme.casefold() == request_parts.scheme.casefold()
        and origin_parts.netloc.casefold() == request_parts.netloc.casefold()
    ):
        return True
    configured = {
        item.strip().rstrip("/")
        for item in os.environ.get("FANTASYCUBE_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173").split(",")
        if item.strip() and item.strip() != "*"
    }
    return origin.rstrip("/") in configured


def request_id_middleware(app) -> None:
    @app.before_request
    def assign_request_id():
        supplied = request.headers.get("X-Request-Id", "").strip()
        g.request_id = supplied if REQUEST_ID_PATTERN.fullmatch(supplied) else uuid.uuid4().hex

    @app.after_request
    def expose_request_id(response):
        request_id = current_request_id()
        response.headers["X-Request-Id"] = request_id
        if response.status_code >= 400 and response.is_json:
            payload = response.get_json(silent=True)
            if isinstance(payload, dict) and "error" in payload and "request_id" not in payload:
                payload["request_id"] = request_id
                response.set_data(jsonify(payload).get_data())
                response.content_type = "application/json"
        return response


def access_control_middleware(app) -> None:
    """Protect APIs when configured and reject cross-origin state changes."""
    @app.before_request
    def enforce_access_control():
        if not request.path.startswith("/api/"):
            return None
        if request.path in {"/api/v1/health"} or request.path.startswith("/api/v1/admin/"):
            return None

        token = os.environ.get("FANTASYCUBE_API_TOKEN", "")
        admin_token = os.environ.get("FANTASYCUBE_ADMIN_TOKEN", "")
        require_auth = bool(token or admin_token) or os.environ.get("FANTASYCUBE_REQUIRE_AUTH", "0").strip().lower() in {"1", "true", "yes", "on"}
        if require_auth:
            supplied = supplied_bearer_token()
            valid_user = bool(token) and hmac.compare_digest(supplied, token)
            valid_admin = bool(admin_token) and hmac.compare_digest(supplied, admin_token)
            if not (valid_user or valid_admin):
                response = jsonify({"error": "authentication required"})
                response.status_code = 401
                response.headers["WWW-Authenticate"] = 'Bearer realm="FantasyCube"'
                return response

        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("Origin")
            if origin and not _origin_allowed(origin):
                return jsonify({"error": "cross-origin request rejected"}), 403
        return None


def security_headers_middleware(app) -> None:
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; "
            "script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "connect-src 'self' blob:; worker-src 'self' blob:; form-action 'self'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif request.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif request.path in {"/", "/index.html"}:
            response.headers["Cache-Control"] = "no-cache"
        else:
            response.headers.setdefault("Cache-Control", "public, max-age=3600")
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers.pop("Server", None)
        return response


def register_error_handlers(app) -> None:
    def payload(message: str):
        return {"error": message, "request_id": current_request_id()}

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return jsonify(payload("file too large")), 413

    @app.errorhandler(BadRequest)
    def bad_request(_error):
        return jsonify(payload("invalid request")), 400

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(payload("not found")), 404

    @app.errorhandler(Exception)
    def server_error(error):
        if isinstance(error, HTTPException):
            return jsonify(payload(error.name.lower())), error.code
        return internal_error()
